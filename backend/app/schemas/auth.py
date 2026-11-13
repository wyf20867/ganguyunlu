"""认证与用户管理相关的请求/响应模型。"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.base import ORMModel


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=64)


class UserBrief(ORMModel):
    id: int
    username: str
    real_name: str | None = None
    role: str
    station_code: str | None = None
    phone: str | None = None
    status: int
    created_at: datetime | None = None


class LoginData(BaseModel):
    token: str
    expires_in: int
    user: UserBrief


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_]+$")
    password: str = Field(..., min_length=6, max_length=64)
    real_name: str | None = Field(None, max_length=50)
    role: Literal["admin", "technician", "approver", "viewer"] = "viewer"
    station_code: str | None = Field("甘谷县公路养护管理站", max_length=50)
    phone: str | None = Field(None, max_length=20)
    status: int = Field(1, ge=0, le=1)


class UserUpdate(BaseModel):
    real_name: str | None = Field(None, max_length=50)
    role: Literal["admin", "technician", "approver", "viewer"] | None = None
    station_code: str | None = Field(None, max_length=50)
    phone: str | None = Field(None, max_length=20)
    status: int | None = Field(None, ge=0, le=1)
    password: str | None = Field(None, min_length=6, max_length=64)
