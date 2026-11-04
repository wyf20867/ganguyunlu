"""养护建议接口。"""
from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_roles
from app.core.errors import BizError
from app.models.entities import MaintenancePlan, User
from app.schemas import PlanReviewRequest, PlanSuggestRequest
from app.services import audit, plans
from app.services.common import fmt_dt

router = APIRouter(prefix="/plans", tags=["养护建议"])


def _plan_dict(row: MaintenancePlan) -> dict:
    return {
        "id": row.id,
        "plan_no": row.plan_no,
        "route_code": row.route_code,
        "element_id": row.element_id,
        "plan_month": row.plan_month,
        "pci_value": float(row.pci_value) if row.pci_value is not None else None,
        "top_distress": row.top_distress,
        "suggestion": row.suggestion,
        "spec_ref": row.spec_ref,
        "priority": row.priority,
        "status": row.status,
        "reviewer_id": row.reviewer_id,
        "review_comment": row.review_comment,
        "published_at": fmt_dt(row.published_at),
        "created_at": fmt_dt(row.created_at),
    }


@router.post("/suggest", summary="按路段与月份生成养护建议草稿")
def suggest(
    payload: PlanSuggestRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("technician", "admin")),
):
    cached = audit.cached_idempotent(db, request, "plans.suggest")
    if cached:
        return cached
    data = plans.suggest(db, payload.route_code, payload.plan_month, payload.element_ids)
    audit.write_operation(
        db, request, user, "suggest", f"{payload.route_code}/{payload.plan_month}", payload.model_dump(), data, 0
    )
    payload_out = {"code": 0, "message": "ok", "data": data}
    audit.store_idempotent(db, request, "plans.suggest", payload_out)
    return payload_out


@router.get("", summary="建议列表")
def list_plans(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status: int | None = Query(None, ge=0, le=2),
    month: str | None = Query(None, pattern=r"^\d{4}-\d{2}$"),
    route_code: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("technician", "approver", "admin", "viewer")),
):
    rows, total = plans.list_plans(db, status, month, route_code, page, page_size)
    return {
        "code": 0,
        "message": "ok",
        "data": {"total": total, "page": page, "page_size": page_size, "list": [_plan_dict(row) for row in rows]},
    }


@router.put("/{plan_id}/review", summary="审核通过 / 退回")
def review_plan(
    plan_id: int,
    payload: PlanReviewRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("approver", "admin")),
):
    plan = db.get(MaintenancePlan, plan_id)
    if not plan:
        raise BizError(4004, "养护建议不存在", 404)
    if plan.status != 0:
        raise BizError(4000, f"建议当前状态 {plan.status}，不能重复审核", 400)
    from_status = plan.status
    if payload.action == "approve":
        plan.status = 1
        plan.published_at = datetime.now()
    else:
        plan.status = 2
    plan.reviewer_id = user.id
    plan.review_comment = payload.comment
    db.commit()
    db.refresh(plan)
    audit.write_review(
        db,
        "plan",
        plan.plan_no,
        "approve" if payload.action == "approve" else "reject",
        str(from_status),
        str(plan.status),
        user.id,
        payload.comment,
    )
    audit.write_operation(
        db, request, user, "review_plan", plan.plan_no, payload.model_dump(), {"status": plan.status}, 0
    )
    return {"code": 0, "message": "ok", "data": _plan_dict(plan)}
