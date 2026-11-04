"""工单中心接口。"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_roles
from app.core.errors import BizError
from app.models.entities import InspectionRecord, MaintenancePlan, RouteElement, User, WorkOrder
from app.schemas import WorkOrderCreate, WorkOrderStatusRequest
from app.services import audit, workorder
from app.services.common import fmt_dt

router = APIRouter(prefix="/work-orders", tags=["工单中心"])


def _order_dict(db: Session, row: WorkOrder) -> dict:
    element = db.scalar(select(RouteElement).where(RouteElement.element_id == row.element_id))
    record = db.scalar(select(InspectionRecord).where(InspectionRecord.record_id == row.record_id))
    return {
        "id": row.id,
        "order_no": row.order_no,
        "record_id": row.record_id,
        "element_id": row.element_id,
        "route_code": element.route_code if element else None,
        "plan_id": row.plan_id,
        "distress_type": row.distress_type,
        "severity": row.severity,
        "assignee": row.assignee,
        "status": row.status,
        "dispatched_at": fmt_dt(row.dispatched_at),
        "finished_at": fmt_dt(row.finished_at),
        "receipt_no": row.receipt_no,
        "cost_yuan": float(row.cost_yuan) if row.cost_yuan is not None else None,
        "created_at": fmt_dt(row.created_at),
        "lead_time_hours": round((row.created_at - record.inspect_time).total_seconds() / 3600, 1)
        if record
        else None,
    }


@router.post("", summary="由已发布建议生成工单并派发")
def create_order(
    payload: WorkOrderCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("technician", "admin")),
):
    cached = audit.cached_idempotent(db, request, "work_orders.create")
    if cached:
        return cached
    if payload.plan_id:
        order = workorder.create_from_plan(db, payload.plan_id, payload.assignee)
    elif payload.record_id:
        order = workorder.create_direct(db, payload.record_id, payload.element_id, payload.assignee)
    else:
        raise BizError(4000, "必须提供 plan_id 或 record_id", 400)
    if payload.cost_yuan is not None:
        order.cost_yuan = payload.cost_yuan
        db.commit()
    data = _order_dict(db, order)
    audit.write_operation(db, request, user, "create_work_order", order.order_no, payload.model_dump(), data, 0)
    payload_out = {"code": 0, "message": "ok", "data": data}
    audit.store_idempotent(db, request, "work_orders.create", payload_out)
    return payload_out


@router.get("", summary="工单列表")
def list_orders(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: int | None = Query(None, ge=0, le=2),
    route_code: str | None = None,
    assignee: str | None = None,
    severity: str | None = None,
    keyword: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(WorkOrder)
    if status is not None:
        stmt = stmt.where(WorkOrder.status == status)
    if route_code:
        sub = select(RouteElement.element_id).where(RouteElement.route_code == route_code)
        stmt = stmt.where(WorkOrder.element_id.in_(sub))
    if assignee:
        stmt = stmt.where(WorkOrder.assignee.like(f"%{assignee}%"))
    if severity:
        stmt = stmt.where(WorkOrder.severity == severity)
    if keyword:
        stmt = stmt.where(WorkOrder.order_no.like(f"%{keyword}%"))
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    rows = list(db.scalars(stmt.order_by(WorkOrder.id.desc()).offset((page - 1) * page_size).limit(page_size)))
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "total": total,
            "page": page,
            "page_size": page_size,
            "list": [_order_dict(db, row) for row in rows],
            "metrics": workorder.loop_metrics(db),
        },
    }


@router.get("/{order_no}", summary="工单详情")
def get_order(order_no: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.scalar(select(WorkOrder).where(WorkOrder.order_no == order_no))
    if not row:
        raise BizError(4004, "工单不存在", 404)
    data = _order_dict(db, row)
    plan = db.get(MaintenancePlan, row.plan_id) if row.plan_id else None
    data["plan"] = (
        {
            "plan_no": plan.plan_no,
            "suggestion": plan.suggestion,
            "spec_ref": plan.spec_ref,
            "status": plan.status,
        }
        if plan
        else None
    )
    return {"code": 0, "message": "ok", "data": data}


@router.put("/{order_no}/status", summary="完工 / 作废回写")
def update_status(
    order_no: str,
    payload: WorkOrderStatusRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("technician", "admin")),
):
    cached = audit.cached_idempotent(db, request, "work_orders.status")
    if cached:
        return cached
    if payload.action == "finish" and not (payload.receipt_no or "").strip():
        raise BizError(4001, "完工必须填写回执号，否则拒绝回写", 400)
    data = workorder.transition(
        db, order_no, payload.action, payload.receipt_no, payload.finished_at, payload.cost_yuan
    )
    audit.write_operation(
        db, request, user, "work_order_status", order_no, payload.model_dump(), data, 0
    )
    payload_out = {"code": 0, "message": "ok", "data": data}
    audit.store_idempotent(db, request, "work_orders.status", payload_out)
    return payload_out
