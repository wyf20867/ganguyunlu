"""路段底座：路线、443 个模型节点、单节点详情与历史。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.errors import BizError
from app.models.entities import (
    InspectionItem,
    InspectionRecord,
    MaintenancePlan,
    Route,
    RouteElement,
    User,
    WorkOrder,
)
from app.schemas import ElementOut, RouteOut
from app.services import pci
from app.services.common import fmt_dt

router = APIRouter(tags=["路段底座"])


@router.get("/routes", summary="县道列表")
def list_routes(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    routes = list(db.scalars(select(Route).where(Route.is_deleted == 0).order_by(Route.route_code)))
    counts = dict(
        db.execute(
            select(RouteElement.route_code, func.count())
            .where(RouteElement.is_deleted == 0)
            .group_by(RouteElement.route_code)
        ).all()
    )
    data = []
    for route in routes:
        item = RouteOut.model_validate(route).model_dump()
        item["element_count"] = counts.get(route.route_code, 0)
        item["pci_avg"] = pci.route_overview(db, route.route_code)["pci_avg"]
        data.append(item)
    return {"code": 0, "message": "ok", "data": data}


@router.get("/routes/{route_code}/elements", summary="路段单元列表（含 GeoJSON 与 PCI 着色）")
def route_elements(
    route_code: str,
    component_type: str | None = Query(None, pattern="^(PAVEMENT|BRIDGE|CULVERT|SLOPE)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(500, ge=1, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    route = db.scalar(select(Route).where(Route.route_code == route_code, Route.is_deleted == 0))
    if not route:
        raise BizError(4004, f"路线 {route_code} 不存在", 404)
    stmt = select(RouteElement).where(RouteElement.route_code == route_code, RouteElement.is_deleted == 0)
    if component_type:
        stmt = stmt.where(RouteElement.component_type == component_type)
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    rows = list(
        db.scalars(stmt.order_by(RouteElement.component_type, RouteElement.seq).offset((page - 1) * page_size).limit(page_size))
    )
    data = []
    for row in rows:
        item = ElementOut.model_validate(row).model_dump()
        value = float(row.pci_value) if row.pci_value is not None else None
        item["pci_level"] = pci.pci_level(value)
        item["risk_color"] = {
            "优": "#52C41A",
            "良": "#95DE64",
            "中": "#FAAD14",
            "次": "#FF7A45",
            "差": "#FF4D4F",
            "unknown": "#BFBFBF",
        }.get(item["pci_level"], "#BFBFBF")
        data.append(item)
    overview = pci.route_overview(db, route_code)
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "route": RouteOut.model_validate(route).model_dump(),
            "summary": overview,
            "total": total,
            "page": page,
            "page_size": page_size,
            "list": data,
        },
    }


@router.get("/elements/{element_id}", summary="模型节点详情")
def element_detail(element_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    element = db.scalar(select(RouteElement).where(RouteElement.element_id == element_id, RouteElement.is_deleted == 0))
    if not element:
        raise BizError(4004, "路段单元不存在", 404)
    value = float(element.pci_value) if element.pci_value is not None else None
    latest_items = list(
        db.scalars(select(InspectionItem).where(InspectionItem.element_id == element_id).order_by(InspectionItem.confirmed_at.desc()).limit(5))
    )
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "element": ElementOut.model_validate(element).model_dump(),
            "pci_level": pci.pci_level(value),
            "top_distress": pci.top_distress(db, element_id=element_id, limit=3),
            "latest_items": [
                {
                    "record_id": item.record_id,
                    "distress_type": item.distress_type,
                    "severity": item.severity,
                    "stk": item.stk,
                    "confirmed_at": fmt_dt(item.confirmed_at),
                }
                for item in latest_items
            ],
        },
    }


@router.get("/elements/{element_id}/history", summary="构件历史病害与工单")
def element_history(element_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    element = db.scalar(select(RouteElement).where(RouteElement.element_id == element_id))
    if not element:
        raise BizError(4004, "路段单元不存在", 404)
    items = list(db.scalars(select(InspectionItem).where(InspectionItem.element_id == element_id).order_by(InspectionItem.confirmed_at.desc())))
    orders = list(db.scalars(select(WorkOrder).where(WorkOrder.element_id == element_id).order_by(WorkOrder.id.desc())))
    plans = list(db.scalars(select(MaintenancePlan).where(MaintenancePlan.element_id == element_id).order_by(MaintenancePlan.id.desc())))
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "element_id": element_id,
            "items": [
                {
                    "record_id": item.record_id,
                    "distress_type": item.distress_type,
                    "severity": item.severity,
                    "stk": item.stk,
                    "quantity": item.quantity,
                    "spec_ref": item.spec_ref,
                    "confirmed_at": fmt_dt(item.confirmed_at),
                }
                for item in items
            ],
            "work_orders": [
                {
                    "order_no": order.order_no,
                    "status": order.status,
                    "severity": order.severity,
                    "receipt_no": order.receipt_no,
                    "dispatched_at": fmt_dt(order.dispatched_at),
                    "finished_at": fmt_dt(order.finished_at),
                }
                for order in orders
            ],
            "plans": [
                {
                    "plan_no": plan.plan_no,
                    "plan_month": plan.plan_month,
                    "status": plan.status,
                    "suggestion": plan.suggestion,
                    "spec_ref": plan.spec_ref,
                }
                for plan in plans
            ],
        },
    }
