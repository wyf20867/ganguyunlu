"""路段底座（县道 / 模型节点）的响应模型。"""
from __future__ import annotations

from datetime import datetime

from app.schemas.base import ORMModel


class RouteOut(ORMModel):
    route_code: str
    route_name: str
    start_stk: str
    end_stk: str
    length_km: float
    pavement_type: str | None
    admin_unit: str | None
    status: int


class ElementOut(ORMModel):
    element_id: str
    route_code: str
    start_stk: str
    end_stk: str
    component_type: str
    seq: int
    lrs_start: float
    lrs_end: float
    geom_type: str | None
    geometry: dict | None
    pci_value: float | None
    created_at: datetime | None
