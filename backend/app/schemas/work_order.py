"""工单相关的请求/响应模型。"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.base import ORMModel


class WorkOrderCreate(BaseModel):
    plan_id: int | None = None
    record_id: str | None = None
    element_id: str | None = None
    assignee: str | None = Field(None, max_length=50)
    cost_yuan: float | None = Field(None, ge=0)


class WorkOrderStatusRequest(BaseModel):
    action: Literal["finish", "cancel"]
    receipt_no: str | None = Field(None, max_length=50)
    finished_at: datetime | None = None
    cost_yuan: float | None = Field(None, ge=0)
    comment: str | None = Field(None, max_length=255)


class WorkOrderOut(ORMModel):
    id: int
    order_no: str
    record_id: str
    element_id: str
    plan_id: int | None
    distress_type: str
    severity: str
    assignee: str | None
    status: int
    dispatched_at: datetime
    finished_at: datetime | None
    receipt_no: str | None
    cost_yuan: float | None
    created_at: datetime | None
