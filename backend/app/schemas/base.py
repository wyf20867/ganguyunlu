"""Pydantic 基础模型：分页、ORM 直出、通用过滤器。"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ORMModel(BaseModel):
    """ORM 对象直出：允许 from_attributes=True。"""

    model_config = ConfigDict(from_attributes=True)


class PageQuery(BaseModel):
    page: int = Field(1, ge=1, description="页码，从 1 开始")
    page_size: int = Field(20, ge=1, le=100, description="每页条数，最大 100")


class BaseFilter(BaseModel):
    """列表类接口的通用过滤基类。"""

    @field_validator("page", "page_size", check_fields=False)
    @classmethod
    def _positive(cls, value: int) -> int:
        return value
