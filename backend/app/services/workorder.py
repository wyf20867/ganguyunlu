"""工单状态机与闭环指标。"""
from __future__ import annotations

from datetime import datetime, timedelta
from statistics import median

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BizError, CODE_RECEIPT_REQUIRED
from app.models.entities import InspectionItem, InspectionRecord, MaintenancePlan, WorkOrder
from app.services.common import month_range


def _order_no(db: Session) -> str:
    prefix = f"WO{datetime.now():%Y%m%d}"
    last = db.scalar(
        select(WorkOrder.order_no)
        .where(WorkOrder.order_no.like(f"{prefix}%"))
        .order_by(WorkOrder.order_no.desc())
        .limit(1)
    )
    seq = int(last[len(prefix):]) + 1 if last and last[len(prefix):].isdigit() else 1
    return f"{prefix}{seq:03d}"


def _source_record(db: Session, element_id: str, month: str | None) -> InspectionRecord | None:
    stmt = (
        select(InspectionRecord)
        .join(InspectionItem, InspectionItem.record_id == InspectionRecord.record_id)
        .where(InspectionItem.element_id == element_id, InspectionRecord.status == 2)
    )
    if month:
        start, end = month_range(month)
        stmt = stmt.where(InspectionRecord.inspect_time >= start, InspectionRecord.inspect_time < end)
    return db.scalar(stmt.order_by(InspectionRecord.inspect_time.desc()).limit(1))


def create_from_plan(db: Session, plan_id: int, assignee: str | None = None) -> WorkOrder:
    plan = db.get(MaintenancePlan, plan_id)
    if not plan:
        raise BizError(4004, "养护建议不存在", 404)
    if plan.status != 1:
        raise BizError(4000, "建议未审核通过，不能生成工单", 400)
    record = _source_record(db, plan.element_id, plan.plan_month)
    if not record:
        record = _source_record(db, plan.element_id, None)
    if not record:
        raise BizError(4000, "该路段缺少已确认巡查记录，无法生成可追溯工单", 400)
    order = WorkOrder(
        order_no=_order_no(db),
        record_id=record.record_id,
        element_id=plan.element_id,
        plan_id=plan.id,
        distress_type=plan.top_distress or "其他",
        severity=plan.priority or "中",
        assignee=assignee or "甘谷县公路养护工程队",
        status=0,
        dispatched_at=datetime.now(),
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def create_direct(db: Session, record_id: str, element_id: str | None, assignee: str | None) -> WorkOrder:
    record = db.scalar(select(InspectionRecord).where(InspectionRecord.record_id == record_id, InspectionRecord.is_deleted == 0))
    if not record:
        raise BizError(4004, "巡查记录不存在", 404)
    item = db.scalar(
        select(InspectionItem).where(InspectionItem.record_id == record_id).order_by(InspectionItem.id.desc()).limit(1)
    )
    if not item:
        raise BizError(4000, "巡查记录未经人工确认，不能生成工单", 400)
    final_element = element_id or item.element_id
    if not final_element:
        raise BizError(4000, "该记录未挂接到路段单元，不能生成工单", 400)
    order = WorkOrder(
        order_no=_order_no(db),
        record_id=record_id,
        element_id=final_element,
        plan_id=None,
        distress_type=item.distress_type,
        severity=item.severity,
        assignee=assignee or "甘谷县公路养护工程队",
        status=0,
        dispatched_at=datetime.now(),
    )
    db.add(order)
    db.commit()
    db.refresh(order)
    return order


def transition(db: Session, order_no: str, action: str, receipt_no: str | None, finished_at: datetime | None, cost_yuan: float | None = None) -> dict:
    order = db.scalar(select(WorkOrder).where(WorkOrder.order_no == order_no))
    if not order:
        raise BizError(4004, "工单不存在", 404)
    if order.status != 0:
        raise BizError(4000, f"工单当前状态 {order.status}，不允许再次变更", 400)
    if action == "finish":
        if not receipt_no or not str(receipt_no).strip():
            raise BizError(CODE_RECEIPT_REQUIRED, "完工必须填写回执号，否则拒绝回写", 400)
        order.status = 1
        order.receipt_no = receipt_no.strip()
        order.finished_at = finished_at or datetime.now()
        if cost_yuan is not None:
            order.cost_yuan = cost_yuan
    elif action == "cancel":
        order.status = 2
        order.finished_at = finished_at or datetime.now()
    else:
        raise BizError(4000, "不支持的动作", 400)
    order.updated_at = datetime.now()
    db.commit()
    db.refresh(order)
    stats = loop_metrics(db)
    lead = lead_time_for(db, order)
    return {
        "order_no": order.order_no,
        "status": order.status,
        "finished_at": order.finished_at,
        "receipt_no": order.receipt_no,
        "loop_rate": stats["loop_rate"],
        "lead_time_hours": lead,
        "eligible_count": stats["eligible_count"],
        "finished_count": stats["finished_count"],
    }


def lead_time_for(db: Session, order: WorkOrder) -> float | None:
    record = db.scalar(select(InspectionRecord).where(InspectionRecord.record_id == order.record_id))
    if not record:
        return None
    seconds = (order.created_at - record.inspect_time).total_seconds()
    return round(seconds / 3600, 1)


def loop_metrics(db: Session, window_days: int = 30) -> dict:
    """闭环率：近 N 天应派工（仅中、重）中 30 天内完工且有回执号的比例。
    贯通时延：已完工工单 median(created_at - inspection_record.inspect_time)。
    """
    now = datetime.now()
    window_start = now - timedelta(days=window_days)
    eligible = list(
        db.scalars(
            select(WorkOrder).where(
                WorkOrder.severity.in_(["中", "重"]),
                WorkOrder.dispatched_at >= window_start,
                WorkOrder.status != 2,
            )
        )
    )
    finished = [order for order in eligible if order.status == 1 and order.receipt_no and order.finished_at]
    total = len(eligible)
    rate = round(len(finished) / total, 4) if total else 0.0

    finished_all = list(
        db.scalars(select(WorkOrder).where(WorkOrder.status == 1, WorkOrder.receipt_no.isnot(None)))
    )
    leads: list[float] = []
    record_map = {
        record.record_id: record
        for record in db.scalars(
            select(InspectionRecord).where(
                InspectionRecord.record_id.in_([order.record_id for order in finished_all])
            )
        )
    } if finished_all else {}
    for order in finished_all:
        record = record_map.get(order.record_id)
        if record:
            leads.append((order.created_at - record.inspect_time).total_seconds() / 3600)
    lead_median = round(median(leads), 1) if leads else 0.0

    return {
        "loop_rate": rate,
        "loop_rate_percent": round(rate * 100, 1),
        "eligible_count": total,
        "finished_count": len(finished),
        "lead_time_hours": lead_median,
        "window_days": window_days,
        "finished_all": len(finished_all),
        "lead_time_samples": len(leads),
    }
