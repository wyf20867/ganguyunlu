"""巡查记录、抽取、挂接与确认环节的请求/响应模型。"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.base import ORMModel


class InspectionCreate(BaseModel):
    # 口语化录入：路线/桩号可不填，由后端从 raw_text 自动识别（识别不到时置空，抽取/确认阶段再补）
    route_code: str | None = Field(None, min_length=3, max_length=10)
    raw_text: str = Field(..., min_length=5, max_length=5000)
    stk_raw: str | None = Field(None, max_length=20)
    inspector: str | None = Field(None, max_length=50)
    inspect_time: datetime | None = None
    photo_count: int = Field(0, ge=0, le=99)
    track_file: str | None = Field(None, max_length=200)
    # 上传接口暂存的照片文件名（tmp_ 前缀），创建记录时归档为 {record_id}_{n}
    photo_files: list[str] = Field(default_factory=list)


class QuantityModel(BaseModel):
    length_m: float | None = Field(None, ge=0, le=10000)
    width_mm: float | None = Field(None, ge=0, le=1000)
    area_m2: float | None = Field(None, ge=0, le=10000)
    depth_mm: float | None = Field(None, ge=0, le=1000)


class SpecRefModel(BaseModel):
    code: str = Field(..., max_length=50)
    clause: str = Field(..., max_length=30)
    version: str = Field(..., max_length=20)


class ExtractedFields(BaseModel):
    route_code: str
    stk: str
    distress_type: str
    severity: str
    quantity: QuantityModel
    spec_ref: SpecRefModel | None = None
    suggestion: str | None = None


class ExtractData(BaseModel):
    record_id: str
    fields: ExtractedFields | None = None
    confidence: float
    need_manual: bool
    manual_reasons: list[str] = []
    retry_count: int = 0
    clause_matched: bool = True


class AttachData(BaseModel):
    record_id: str
    element_id: str | None
    attach_method: str
    attach_confidence: float
    offset_m: float
    route_code: str
    stk: str | None
    component_type: str | None
    geometry: dict[str, Any] | None = None
    queue: str = "attached"


class ConfirmRequest(BaseModel):
    route_code: str = Field(..., min_length=3, max_length=10)
    stk: str = Field(..., max_length=20)
    distress_type: Literal[
        "裂缝类", "坑槽", "车辙", "松散", "沉陷", "泛油", "修补不良", "其他"
    ]
    severity: Literal["轻", "中", "重"]
    quantity: QuantityModel = Field(default_factory=QuantityModel)
    spec_ref: SpecRefModel | None = None
    suggestion: str | None = Field(None, max_length=200)
    element_id: str | None = Field(None, max_length=50)
    attach_method: str | None = Field(None, max_length=20)
    attach_confidence: float | None = Field(None, ge=0, le=1)
    manual_review: bool = Field(False, description="低置信度记录需勾选逐字段人工核对")
    comment: str | None = Field(None, max_length=255)


class RejectRequest(BaseModel):
    reason: str = Field(..., min_length=2, max_length=255)


class InspectionItemOut(ORMModel):
    item_id: str
    record_id: str
    element_id: str | None
    attach_method: str | None
    attach_confidence: float | None
    stk: str
    distress_type: str
    severity: str
    quantity: dict | None
    spec_ref: dict | None
    confirmed_by: int
    confirmed_at: datetime


class InspectionOut(ORMModel):
    id: int
    record_id: str
    route_code: str
    raw_text: str
    stk_raw: str | None
    inspector: str | None
    inspect_time: datetime
    photo_count: int
    track_file: str | None
    status: int
    confidence: float | None
    need_manual: int
    created_at: datetime | None
    updated_at: datetime | None
