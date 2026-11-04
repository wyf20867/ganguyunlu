"""巡查接口：创建、队列、抽取、挂接、确认、退回。"""
from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta

from fastapi import APIRouter, Body, Depends, Query, Request
from pydantic import ValidationError
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_roles
from app.core.errors import BizError
from app.models.entities import (
    InspectionItem,
    InspectionRecord,
    OperationLog,
    ReviewLog,
    Route,
    RouteElement,
    User,
    WorkOrder,
)
from app.schemas import (
    AttachData,
    ConfirmRequest,
    ExtractData,
    InspectionCreate,
    InspectionItemOut,
    InspectionOut,
    RejectRequest,
)
from app.services import attach, audit, extractor, knowledge
from app.services.common import fmt_dt, m_to_stk, page_payload, stk_to_m

router = APIRouter(prefix="/inspections", tags=["巡查工作台"])

logger = logging.getLogger("inspection")

SEVERITY_HEAVY = "重"
DATE_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d")


def _parse_query_datetime(value: str, field: str) -> datetime:
    """查询参数的日期解析：非法格式返回 400，而不是让 ValueError 冒成 500。"""
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value.strip(), fmt)
        except ValueError:
            continue
    raise BizError(4000, f"参数 {field} 日期格式非法：{value}，应为 YYYY-MM-DD", 400)


def _build_extract_data(db: Session, record: InspectionRecord, result: dict) -> dict:
    """把抽取结果包成响应模型；模型返回越界字段时降级为规则抽取结果，保证接口 200。"""

    def _dump(payload: dict, manual: bool = False) -> dict:
        return ExtractData(
            record_id=record.record_id,
            fields=payload["fields"] if (payload["fields"] or {}).get("stk") else None,
            confidence=payload["confidence"],
            need_manual=payload["need_manual"] or manual,
            manual_reasons=payload["manual_reasons"],
            retry_count=0,
            clause_matched=payload["clause_matched"],
        ).model_dump()

    try:
        data = _dump(result)
    except ValidationError as exc:
        logger.warning(
            "抽取结果未通过 schema 校验，降级为规则抽取 record=%s: %s",
            record.record_id,
            exc.errors()[:3],
        )
        fallback = extractor.rule_extract(db, record)
        fallback["manual_reasons"] = list(fallback.get("manual_reasons") or []) + ["schema_validation_failed"]
        data = _dump(fallback, manual=True)
        result["confidence"] = fallback["confidence"]
        result["need_manual"] = True
        result["manual_reasons"] = fallback["manual_reasons"]
        result["clause_matched"] = fallback["clause_matched"]
        result["engine"] = fallback["engine"]
    data["engine"] = result["engine"]
    return data


def _record_or_404(db: Session, record_id: str) -> InspectionRecord:
    record = db.scalar(
        select(InspectionRecord).where(InspectionRecord.record_id == record_id, InspectionRecord.is_deleted == 0)
    )
    if not record:
        raise BizError(4004, f"巡查记录 {record_id} 不存在", 404)
    return record


def _latest_extract(db: Session, record_id: str) -> dict | None:
    log = db.scalar(
        select(OperationLog)
        .where(OperationLog.action == "extract", OperationLog.target == record_id, OperationLog.result == 0)
        .order_by(OperationLog.id.desc())
        .limit(1)
    )
    return log.response if log else None


def _retry_count(db: Session, record_id: str) -> int:
    return int(
        db.scalar(
            select(func.count()).select_from(OperationLog).where(
                OperationLog.action == "extract",
                OperationLog.target == record_id,
                OperationLog.result == 2,
            )
        ) or 0
    )


@router.post("", summary="创建原始巡查记录")
def create_inspection(
    payload: InspectionCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("technician", "admin")),
):
    cached = audit.cached_idempotent(db, request, "inspections.create")
    if cached:
        return cached
    route = db.scalar(select(Route).where(Route.route_code == payload.route_code, Route.is_deleted == 0))
    if not route:
        raise BizError(4004, f"路线 {payload.route_code} 不存在", 404)
    inspect_time = payload.inspect_time or datetime.now()
    prefix = f"XJ-{inspect_time:%Y-%m%d}"
    seq = int(
        db.scalar(
            select(func.count()).select_from(InspectionRecord).where(InspectionRecord.record_id.like(f"{prefix}%"))
        ) or 0
    ) + 1
    record_id = f"{prefix}-{seq:03d}"
    record = InspectionRecord(
        record_id=record_id,
        route_code=payload.route_code,
        raw_text=payload.raw_text.strip(),
        stk_raw=payload.stk_raw,
        inspector=payload.inspector or user.real_name,
        inspect_time=inspect_time,
        photo_count=payload.photo_count,
        track_file=payload.track_file,
        status=0,
        created_by=user.id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    audit.write_operation(
        db, request, user, "create_inspection", record_id, payload.model_dump(), {"record_id": record_id}, 0
    )
    payload_out = {"code": 0, "message": "ok", "data": InspectionOut.model_validate(record).model_dump(mode="json")}
    audit.store_idempotent(db, request, "inspections.create", payload_out)
    return payload_out


@router.get("", summary="巡查记录列表（待处理队列）")
def list_inspections(
    request: Request,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    route_code: str | None = None,
    status: str | None = Query(None, description="0/1/2/3，支持逗号分隔"),
    date_from: str | None = None,
    date_to: str | None = None,
    need_manual: int | None = Query(None, ge=0, le=1),
    attach_status: str | None = Query(None, pattern="^(attached|unattached)$"),
    keyword: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(InspectionRecord).where(InspectionRecord.is_deleted == 0)
    if route_code:
        stmt = stmt.where(InspectionRecord.route_code == route_code)
    if status:
        try:
            values = [int(item) for item in status.split(",") if item.strip()]
        except ValueError as exc:
            raise BizError(4000, "status 参数非法", 400) from exc
        stmt = stmt.where(InspectionRecord.status.in_(values))
    if date_from:
        stmt = stmt.where(InspectionRecord.inspect_time >= _parse_query_datetime(date_from, "date_from"))
    if date_to:
        stmt = stmt.where(
            InspectionRecord.inspect_time
            < _parse_query_datetime(date_to, "date_to") + timedelta(days=1)
        )
    if need_manual is not None:
        stmt = stmt.where(InspectionRecord.need_manual == need_manual)
    if keyword:
        like = f"%{keyword}%"
        stmt = stmt.where(
            or_(
                InspectionRecord.record_id.like(like),
                InspectionRecord.raw_text.like(like),
                InspectionRecord.stk_raw.like(like),
            )
        )
    if attach_status == "unattached":
        sub = select(InspectionItem.record_id).where(InspectionItem.element_id.is_(None))
        stmt = stmt.where(InspectionRecord.record_id.in_(sub))
    elif attach_status == "attached":
        # 存在已挂接明细，且没有遗留未挂接明细
        attached = select(InspectionItem.record_id).where(InspectionItem.element_id.isnot(None))
        pending = select(InspectionItem.record_id).where(InspectionItem.element_id.is_(None))
        stmt = stmt.where(
            InspectionRecord.record_id.in_(attached),
            InspectionRecord.record_id.notin_(pending),
        )
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    rows = list(
        db.scalars(stmt.order_by(InspectionRecord.inspect_time.desc()).offset((page - 1) * page_size).limit(page_size))
    )
    return {
        "code": 0,
        "message": "ok",
        "data": page_payload([InspectionOut.model_validate(row).model_dump() for row in rows], total, page, page_size),
    }


@router.get("/pending-attach", summary="待挂接队列")
def pending_attach(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = (
        select(InspectionRecord)
        .join(InspectionItem, InspectionItem.record_id == InspectionRecord.record_id)
        .where(InspectionItem.element_id.is_(None), InspectionRecord.is_deleted == 0)
        .distinct()
    )
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    rows = list(db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)))
    return {
        "code": 0,
        "message": "ok",
        "data": page_payload(
            [InspectionOut.model_validate(row).model_dump() for row in rows], total, page, page_size
        ),
    }


@router.get("/{record_id}", summary="巡查记录详情")
def get_inspection(record_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    record = _record_or_404(db, record_id)
    items = list(db.scalars(select(InspectionItem).where(InspectionItem.record_id == record_id)))
    reviews = list(
        db.scalars(select(ReviewLog).where(ReviewLog.biz_id == record_id).order_by(ReviewLog.id))
    )
    element = None
    if items and items[-1].element_id:
        element = db.scalar(select(RouteElement).where(RouteElement.element_id == items[-1].element_id))
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "record": InspectionOut.model_validate(record).model_dump(),
            "extraction": _latest_extract(db, record_id),
            "items": [InspectionItemOut.model_validate(item).model_dump() for item in items],
            "reviews": [
                {
                    "action": review.action,
                    "from_status": review.from_status,
                    "to_status": review.to_status,
                    "operator_id": review.operator_id,
                    "comment": review.comment,
                    "created_at": fmt_dt(review.created_at),
                }
                for review in reviews
            ],
            "element": {
                "element_id": element.element_id,
                "stk_range": f"{element.start_stk}-{element.end_stk}",
                "pci": float(element.pci_value) if element.pci_value is not None else None,
                "geometry": element.geometry,
            }
            if element
            else None,
            "track_file": record.track_file,
        },
    }


@router.post("/{record_id}/extract", summary="AI 结构化抽取")
def extract_record(
    record_id: str,
    request: Request,
    simulate_failure: bool = Query(False, description="演示 R4：模拟模型返回非法 JSON"),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("technician", "admin")),
):
    record = _record_or_404(db, record_id)
    if record.status == 2:
        raise BizError(4090, "记录已确认入库，不能重新抽取", 409)
    retries = _retry_count(db, record_id)
    started = time.perf_counter()
    if simulate_failure:
        db.add(
            OperationLog(
                trace_id=getattr(request.state, "trace_id", "-"),
                actor_id=user.id,
                action="extract",
                target=record_id,
                request={"simulate_failure": True},
                response={"error": "JSON parse failed (simulated)"},
                latency_ms=0,
                result=2,
            )
        )
        db.commit()
        retries += 1
        if retries >= 2:
            record.need_manual = 1
            db.commit()
            return {
                "code": 4003,
                "message": "JSON 连续两次解析失败，已停止重试并转人工录入（R4）",
                "data": {
                    "record_id": record_id,
                    "retry_count": retries,
                    "need_manual": True,
                    "manual_reasons": ["json_parse_failed_twice"],
                },
            }
        return {
            "code": 5001,
            "message": "模型返回非法 JSON，已记录本次失败，可重试一次（R4）",
            "data": {"record_id": record_id, "retry_count": retries},
        }

    result = extractor.extract(db, record)
    latency = int((time.perf_counter() - started) * 1000)
    data = _build_extract_data(db, record, result)
    record.status = 1
    record.confidence = data["confidence"]
    record.need_manual = 1 if data["need_manual"] else 0
    if (data.get("fields") or {}).get("stk") and not record.stk_raw:
        record.stk_raw = data["fields"]["stk"]
    db.commit()

    audit.write_operation(db, request, user, "extract", record_id, {"record_id": record_id}, data, latency, 0)
    return {"code": 0, "message": "ok", "data": data}


@router.post("/{record_id}/attach", summary="挂接路段模型")
def attach_record(
    record_id: str,
    request: Request,
    element_id: str | None = Query(None, description="人工指定单元（manual）"),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("technician", "admin")),
):
    record = _record_or_404(db, record_id)
    extraction = _latest_extract(db, record_id) or {}
    stk = (extraction.get("fields") or {}).get("stk") or record.stk_raw
    started = time.perf_counter()
    if element_id:
        element = db.scalar(select(RouteElement).where(RouteElement.element_id == element_id))
        if not element:
            raise BizError(4004, "指定路段单元不存在", 404)
        result = {
            "element_id": element.element_id,
            "attach_method": "manual",
            "attach_confidence": 1.0,
            "offset_m": 0.0,
            "route_code": record.route_code,
            "stk": stk or element.start_stk,
            "component_type": element.component_type,
            "geometry": element.geometry,
            "queue": "attached",
        }
    else:
        result = attach.attach(db, record.route_code, stk, record.track_file)
    data = AttachData(record_id=record_id, **result).model_dump()
    latency = int((time.perf_counter() - started) * 1000)
    audit.write_operation(
        db,
        request,
        user,
        "attach",
        record_id,
        {"record_id": record_id, "stk": stk},
        data,
        latency,
        0 if result["element_id"] else 1,
    )
    return {"code": 0, "message": "ok", "data": data}


@router.put("/{record_id}/confirm", summary="人工确认字段与挂接，写入病害明细")
def confirm_inspection(
    record_id: str,
    payload: ConfirmRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("technician", "approver", "admin")),
):
    record = _record_or_404(db, record_id)
    if record.status == 2:
        raise BizError(4090, "该记录已确认，不能重复确认", 409)
    if record.status == 3:
        raise BizError(4000, "已退回记录需重新抽取后再确认", 400)
    if record.confidence is not None and float(record.confidence) < 0.75 and not payload.manual_review:
        raise BizError(4000, "抽取置信度低于 0.75（R1），必须逐字段人工核对并勾选 manual_review", 400)
    if not stk_to_m(payload.stk):
        raise BizError(4000, f"桩号格式非法：{payload.stk}，应为 K12+350", 400)

    prior = int(
        db.scalar(
            select(func.count()).select_from(ReviewLog).where(
                ReviewLog.biz_id == record_id, ReviewLog.biz_type == "record", ReviewLog.action == "force_manual"
            )
        ) or 0
    )
    if payload.severity == SEVERITY_HEAVY:
        if user.role == "technician" and prior == 0:
            audit.write_review(
                db,
                "record",
                record_id,
                "force_manual",
                str(record.status),
                "待股长复核",
                user.id,
                "R2 严重病害：技术员初核，需股长签字",
            )
            raise BizError(
                4002,
                "严重病害（R2）需双人复核：技术员确认后，必须由股长再次提交确认",
                400,
                {"double_review": True, "stage": "technician_confirmed"},
            )
        if user.role not in {"approver", "admin"}:
            raise BizError(4030, "严重病害的第二次确认必须由股长（approver）完成", 403)

    if not payload.spec_ref and not (payload.suggestion or "").strip():
        raise BizError(4000, "无匹配条文（R3），必须手写处置意见后才能确认", 400)

    element = None
    if payload.element_id:
        element = db.scalar(select(RouteElement).where(RouteElement.element_id == payload.element_id))
        if not element:
            raise BizError(4004, "指定的路段单元不存在", 404)
        attach_method = "manual"
        attach_confidence = 1.0
    else:
        result = attach.attach(db, payload.route_code, payload.stk, record.track_file)
        element = db.scalar(select(RouteElement).where(RouteElement.element_id == result["element_id"])) if result["element_id"] else None
        attach_method = result["attach_method"]
        attach_confidence = result["attach_confidence"]

    item_no = f"IT-{record_id}-01"
    exists = db.scalar(select(InspectionItem).where(InspectionItem.item_id == item_no))
    if exists:
        raise BizError(4090, "该记录已存在病害明细", 409)
    item = InspectionItem(
        item_id=item_no,
        record_id=record_id,
        element_id=element.element_id if element else None,
        attach_method=attach_method,
        attach_confidence=attach_confidence,
        stk=payload.stk,
        distress_type=payload.distress_type,
        severity=payload.severity,
        quantity=payload.quantity.model_dump(),
        spec_ref=payload.spec_ref.model_dump() if payload.spec_ref else None,
        confirmed_by=user.id,
        confirmed_at=datetime.now(),
    )
    from_status = record.status
    record.status = 2
    record.need_manual = 0
    record.stk_raw = payload.stk
    db.add(item)
    db.commit()
    audit.write_review(
        db,
        "record",
        record_id,
        "approve",
        str(from_status),
        "2",
        user.id,
        payload.comment or ("严重病害股长复核" if payload.severity == SEVERITY_HEAVY else "字段与挂接已人工确认"),
    )
    audit.write_operation(
        db, request, user, "confirm", record_id, payload.model_dump(), {"item_id": item_no, "element_id": item.element_id}, 0
    )
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "record_id": record_id,
            "status": record.status,
            "item": InspectionItemOut.model_validate(item).model_dump(),
            "element_id": item.element_id,
            "need_manual": False,
        },
    }


@router.put("/{record_id}/reject", summary="退回重录")
def reject_inspection(
    record_id: str,
    payload: RejectRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("technician", "approver", "admin")),
):
    record = _record_or_404(db, record_id)
    if record.status not in (0, 1):
        raise BizError(4000, "只有待处理或已抽取记录可以退回", 400)
    from_status = record.status
    record.status = 3
    record.need_manual = 1
    db.commit()
    audit.write_review(db, "record", record_id, "reject", str(from_status), "3", user.id, payload.reason)
    audit.write_operation(db, request, user, "reject", record_id, payload.model_dump(), {"status": 3}, 0)
    return {"code": 0, "message": "ok", "data": {"record_id": record_id, "status": 3}}


@router.delete("/{record_id}", summary="删除巡查记录（软删除，已确认/已派工禁止）")
def delete_inspection(
    record_id: str,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("technician", "admin")),
):
    record = _record_or_404(db, record_id)
    if record.status == 2:
        raise BizError(4000, "已确认记录已形成病害明细，不能删除", 400)
    order_count = int(
        db.scalar(select(func.count()).select_from(WorkOrder).where(WorkOrder.record_id == record_id)) or 0
    )
    if order_count:
        raise BizError(4000, "记录已派工，不能删除", 400)
    record.is_deleted = 1
    db.commit()
    audit.write_operation(db, request, user, "delete_inspection", record_id, {"record_id": record_id}, {"deleted": True}, 0)
    return {"code": 0, "message": "ok", "data": {"record_id": record_id, "deleted": True}}


@router.get("/{record_id}/history", summary="该记录关联的工单")
def record_history(record_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    _record_or_404(db, record_id)
    rows = list(db.scalars(select(WorkOrder).where(WorkOrder.record_id == record_id)))
    return {
        "code": 0,
        "message": "ok",
        "data": [
            {
                "order_no": row.order_no,
                "element_id": row.element_id,
                "status": row.status,
                "receipt_no": row.receipt_no,
                "finished_at": fmt_dt(row.finished_at),
            }
            for row in rows
        ],
    }
