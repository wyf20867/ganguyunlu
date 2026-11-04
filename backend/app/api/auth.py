"""认证接口。"""
from __future__ import annotations

import logging
import time
from datetime import datetime

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.errors import BizError, CODE_UNAUTHORIZED
from app.core.security import create_token, verify_password
from app.models.entities import User
from app.schemas import LoginRequest, LoginData, UserBrief
from app.services import audit

router = APIRouter(prefix="/auth", tags=["认证"])
logger = logging.getLogger("auth")

# 登录失败计数（内存，进程重启后清零；锁定期间拒绝登录）
_failures: dict[str, dict] = {}


def _check_locked(username: str) -> None:
    state = _failures.get(username)
    if not state:
        return
    locked_until = state.get("locked_until")
    if locked_until and locked_until > time.time():
        wait = int(locked_until - time.time())
        raise BizError(CODE_UNAUTHORIZED, f"登录失败次数过多，请 {wait} 秒后再试", 401)


@router.post("/login", summary="账号密码登录")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    _check_locked(payload.username)
    user = db.scalar(select(User).where(User.username == payload.username, User.is_deleted == 0))
    if not user or not verify_password(payload.password, user.password_hash):
        state = _failures.setdefault(payload.username, {"count": 0, "locked_until": None})
        state["count"] += 1
        if state["count"] >= settings.login_max_fail:
            state["locked_until"] = time.time() + settings.login_lock_minutes * 60
            state["count"] = 0
        logger.warning("登录失败 username=%s", payload.username)
        raise BizError(CODE_UNAUTHORIZED, "账号或密码错误", 401)
    if user.status != 1:
        raise BizError(CODE_UNAUTHORIZED, "账号已禁用，请联系管理员", 401)
    _failures.pop(payload.username, None)
    token = create_token(user.id, user.username, user.role)
    audit.write_operation(
        db,
        request,
        user,
        "login",
        user.username,
        {"username": payload.username},
        {"user_id": user.id, "role": user.role},
    )
    return {
        "code": 0,
        "message": "ok",
        "data": LoginData(
            token=token,
            expires_in=settings.token_expire_minutes * 60,
            user=UserBrief.model_validate(user),
        ).model_dump(),
    }


@router.post("/refresh", summary="刷新 Token")
def refresh(user: User = Depends(get_current_user)):
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "token": create_token(user.id, user.username, user.role),
            "expires_in": settings.token_expire_minutes * 60,
        },
    }


@router.get("/me", summary="当前用户与角色")
def me(user: User = Depends(get_current_user)):
    return {"code": 0, "message": "ok", "data": UserBrief.model_validate(user).model_dump()}
