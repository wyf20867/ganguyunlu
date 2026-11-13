"""路段分析（PCI 趋势 / 病害 Top3 / 单元着色）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.errors import BizError
from app.models.entities import Route, RouteElement, User
from app.services import pci

router = APIRouter(prefix="/analytics", tags=["路段分析"])


@router.get("/pci", summary="PCI 趋势与病害 Top3")
def pci_trend(
    route_code: str | None = None,
    element_id: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if route_code:
        route = db.scalar(select(Route).where(Route.route_code == route_code, Route.is_deleted == 0))
        if not route:
            raise BizError(4004, f"路线 {route_code} 不存在", 404)
    if element_id:
        element = db.scalar(select(RouteElement).where(RouteElement.element_id == element_id))
        if not element:
            raise BizError(4004, "路段单元不存在", 404)
        route_code = element.route_code
        trend = pci.trend(element_id=element_id)
        current_pci = float(element.pci_value) if element.pci_value is not None else None
        scope = {
            "type": "element",
            "element_id": element_id,
            "stk_range": f"{element.start_stk}-{element.end_stk}",
        }
    else:
        trend = pci.trend(route_code=route_code)
        # 路线维度也要有当前值：优先取最近一期检测均值，没有检测数据时回退到单元 PCI 均值
        overview = pci.route_overview(db, route_code) if route_code else None
        current_pci = trend[-1]["pci"] if trend else (overview or {}).get("pci_avg")
        scope = {"type": "route", "route_code": route_code}

    routes = list(db.scalars(select(Route).where(Route.is_deleted == 0).order_by(Route.route_code)))
    overviews = [pci.route_overview(db, route.route_code) | {"route_code": route.route_code} for route in routes]
    elements = []
    if route_code:
        rows = list(
            db.scalars(
                select(RouteElement)
                .where(RouteElement.route_code == route_code, RouteElement.is_deleted == 0)
                .order_by(RouteElement.component_type, RouteElement.seq)
            )
        )
        elements = [
            {
                "element_id": row.element_id,
                "route_code": row.route_code,
                "component_type": row.component_type,
                "stk_range": f"{row.start_stk}-{row.end_stk}",
                "pci": float(row.pci_value) if row.pci_value is not None else None,
                "pci_level": pci.pci_level(float(row.pci_value) if row.pci_value is not None else None),
                "lrs_start": float(row.lrs_start),
                "lrs_end": float(row.lrs_end),
            }
            for row in rows
        ]
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "scope": scope,
            "current_pci": current_pci,
            "pci_trend": trend,
            "top_distress": pci.top_distress(db, route_code=route_code, element_id=element_id, limit=3),
            "route_overviews": overviews,
            "elements": elements,
            "notes": [
                "PCI 趋势来自 backend/app/resources/perception/detection_2025.csv（5 期检测样例，428 单元 × 5 = 2140 行）",
                "病害 Top3 来自已确认巡查明细（t_inspection_item），按记录数统计",
            ],
        },
    }
