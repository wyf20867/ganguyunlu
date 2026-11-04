"""鉴权依赖：解析 Bearer Token，校验角色。"""
from __future__ import annotations

from collections.abc import Callable

import jwt
from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import BizError, CODE_FORBIDDEN, CODE_UNAUTHORIZED
from app.core.security import decode_token
from app.models.entities import User

ROLE_NAMES = {
    "admin": "系统管理员",
    "technician": "技术员",
    "approver": "股长（审核）",
    "viewer": "只读用户",
}


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise BizError(CODE_UNAUTHORIZED, "未登录或缺少 Token", 401)
    token = auth.split(" ", 1)[1].strip()
    try:
        payload = decode_token(token)
    except jwt.ExpiredSignatureError as exc:
        raise BizError(CODE_UNAUTHORIZED, "Token 已过期，请重新登录", 401) from exc
    except jwt.PyJWTError as exc:
        raise BizError(CODE_UNAUTHORIZED, "Token 无效", 401) from exc
    user = db.get(User, int(payload.get("sub", 0)))
    if not user or user.status != 1 or user.is_deleted:
        raise BizError(CODE_UNAUTHORIZED, "账号不存在或已禁用", 401)
    return user


def require_roles(*roles: str) -> Callable:
    def _checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise BizError(CODE_FORBIDDEN, f"当前角色 {user.role} 无权限执行该操作", 403)
        return user

    return _checker


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "-"
