"""养护建议生成与审核。"""
from __future__ import annotations

from collections import Counter
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BizError
from app.models.entities import InspectionItem, InspectionRecord, KnowledgeDoc, MaintenancePlan, Route, RouteElement
from app.services import knowledge
from app.services.common import month_range

PRIORITY_BY_SEVERITY = {"重": "重", "中": "中", "轻": "轻"}


def _plan_no(db: Session) -> str:
    prefix = f"PL{datetime.now():%Y%m%d}"
    last = db.scalar(
        select(MaintenancePlan.plan_no)
        .where(MaintenancePlan.plan_no.like(f"{prefix}%"))
        .order_by(MaintenancePlan.plan_no.desc())
        .limit(1)
    )
    seq = int(last[len(prefix):]) + 1 if last and last[len(prefix):].isdigit() else 1
    return f"{prefix}{seq:03d}"


def _suggestion(distress: str, quantity: dict | None) -> str:
    quantity = quantity or {}
    if distress == "裂缝类":
        width = quantity.get("width_mm") or 3
        return f"裂缝宽度{width:g}mm，建议灌缝后观测30天，雨季前完成"[:80]
    if distress == "坑槽":
        area = quantity.get("area_m2") or 1
        return f"坑槽面积{area:g}㎡，建议48小时内冷补，7日内热补"[:80]
    if distress == "车辙":
        depth = quantity.get("depth_mm") or 10
        return f"车辙深度{depth:g}mm，建议铣刨罩面，雨季前完成"[:80]
    if distress == "沉陷":
        return "路基沉陷，建议开挖换填并完善排水，完工后观测30天"
    if distress == "松散":
        return "路面松散，建议清扫后喷洒再生剂并撒布集料"
    if distress == "泛油":
        return "路面泛油，建议撒布石屑吸附，持续观测"
    if distress == "修补不良":
        return "旧修补层脱落，建议凿除后重做并检查基层"
    return "现场核实后按养护规范处置，留存施工前后照片"


def _latest_quantity(db: Session, element_id: str, month: str) -> dict | None:
    start, end = month_range(month)
    item = db.scalar(
        select(InspectionItem)
        .where(
            InspectionItem.element_id == element_id,
            InspectionItem.confirmed_at >= start,
            InspectionItem.confirmed_at < end,
        )
        .order_by(InspectionItem.confirmed_at.desc())
        .limit(1)
    )
    return item.quantity if item else None


def suggest(db: Session, route_code: str, plan_month: str, element_ids: list[str] | None = None) -> dict:
    route = db.scalar(select(Route).where(Route.route_code == route_code, Route.is_deleted == 0))
    if not route:
        raise BizError(4004, f"路线 {route_code} 不存在", 404)
    start, end = month_range(plan_month)

    stmt = (
        select(InspectionItem)
        .join(InspectionRecord, InspectionRecord.record_id == InspectionItem.record_id)
        .where(
            InspectionRecord.route_code == route_code,
            InspectionRecord.status == 2,
            InspectionRecord.inspect_time >= start,
            InspectionRecord.inspect_time < end,
            InspectionItem.element_id.isnot(None),
        )
    )
    if element_ids:
        stmt = stmt.where(InspectionItem.element_id.in_(element_ids))
    items = list(db.scalars(stmt))
    if not items:
        raise BizError(4000, f"{route_code} 在 {plan_month} 没有已确认的巡查记录，不能生成建议", 400)

    grouped: dict[str, list[InspectionItem]] = {}
    for item in items:
        grouped.setdefault(item.element_id or "", []).append(item)

    # 未指定单元时，按 PCI 从低到高优先输出 3 条重点建议（对应设计文档示例）
    element_pci = {}
    for element_id in grouped:
        element = db.scalar(select(RouteElement).where(RouteElement.element_id == element_id))
        element_pci[element_id] = float(element.pci_value) if element and element.pci_value is not None else 100.0
    ordered = sorted(grouped.items(), key=lambda pair: element_pci.get(pair[0], 100.0))
    limit_to = None if element_ids else 3

    created: list[dict] = []
    manual_required: list[dict] = []
    skipped: list[dict] = []
    for element_id, rows in ordered:
        if limit_to is not None and len(created) >= limit_to:
            break
        existing = db.scalar(
            select(MaintenancePlan).where(
                MaintenancePlan.element_id == element_id,
                MaintenancePlan.plan_month == plan_month,
                MaintenancePlan.status != 2,
            )
        )
        if existing:
            skipped.append({"element_id": element_id, "reason": f"已存在建议 {existing.plan_no}"})
            continue
        counter = Counter(row.distress_type for row in rows)
        top_distress = counter.most_common(1)[0][0]
        severity = "重" if any(row.severity == "重" for row in rows) else (
            "中" if any(row.severity == "中" for row in rows) else "轻"
        )
        top_row = next((row for row in rows if row.distress_type == top_distress), rows[0])
        clause: KnowledgeDoc | None = knowledge.find_clause(db, top_distress, " ".join(r.record_id for r in rows))
        if not clause:
            manual_required.append(
                {
                    "element_id": element_id,
                    "top_distress": top_distress,
                    "reason": "no_clause",
                    "note": "知识库无匹配条文，按 R3 禁止自动生成建议，请手写处置意见",
                }
            )
            continue
        element = db.scalar(select(RouteElement).where(RouteElement.element_id == element_id))
        pci = float(element.pci_value) if element and element.pci_value is not None else None
        suggestion_text = _suggestion(top_distress, top_row.quantity)
        plan = MaintenancePlan(
            plan_no=_plan_no(db),
            route_code=route_code,
            element_id=element_id,
            plan_month=plan_month,
            pci_value=pci,
            top_distress=top_distress,
            suggestion=suggestion_text,
            spec_ref={"code": clause.doc_code, "clause": clause.clause_no, "version": clause.version},
            priority=PRIORITY_BY_SEVERITY.get(severity, "中"),
            status=0,
        )
        db.add(plan)
        db.flush()
        created.append(
            {
                "plan_id": plan.id,
                "plan_no": plan.plan_no,
                "element_id": element_id,
                "pci": pci,
                "top_distress": top_distress,
                "severity": severity,
                "suggestion": suggestion_text,
                "spec_ref": plan.spec_ref,
                "priority": plan.priority,
                "status": 0,
            }
        )
    db.commit()
    if not created and not manual_required and skipped:
        raise BizError(4090, "该路段本月已生成过建议，未重复创建", 409, {"skipped": skipped})
    if not created and manual_required:
        raise BizError(4000, "全部命中 R3（无匹配条文），需人工填写处置意见", 400, {"manual_required": manual_required})
    return {
        "route_code": route_code,
        "plan_month": plan_month,
        "count": len(created),
        "items": created,
        "manual_required": manual_required,
        "skipped": skipped,
        "status": 0,
        "note": "建议为草稿，需股长审核通过后才能生成工单",
    }


def list_plans(db: Session, status: int | None, month: str | None, route_code: str | None, page: int, page_size: int):
    stmt = select(MaintenancePlan)
    if status is not None:
        stmt = stmt.where(MaintenancePlan.status == status)
    if month:
        stmt = stmt.where(MaintenancePlan.plan_month == month)
    if route_code:
        stmt = stmt.where(MaintenancePlan.route_code == route_code)
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    rows = list(db.scalars(stmt.order_by(MaintenancePlan.id.desc()).offset((page - 1) * page_size).limit(page_size)))
    return rows, total