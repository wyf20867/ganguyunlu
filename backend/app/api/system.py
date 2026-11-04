"""系统管理：用户 CRUD 与审计日志。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import require_roles
from app.core.errors import BizError
from app.core.security import hash_password
from app.models.entities import OperationLog, ReviewLog, User
from app.schemas import UserBrief, UserCreate, UserUpdate
from app.services import audit
from app.services.common import fmt_dt

router = APIRouter(prefix="/system", tags=["系统管理"])


@router.get("/users", summary="用户列表")
def list_users(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    role: str | None = None,
    keyword: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
):
    stmt = select(User).where(User.is_deleted == 0)
    if role:
        stmt = stmt.where(User.role == role)
    if keyword:
        like = f"%{keyword}%"
        stmt = stmt.where(or_(User.username.like(like), User.real_name.like(like)))
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    rows = list(db.scalars(stmt.order_by(User.id).offset((page - 1) * page_size).limit(page_size)))
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "total": total,
            "page": page,
            "page_size": page_size,
            "list": [UserBrief.model_validate(row).model_dump() for row in rows],
        },
    }


@router.post("/users", summary="新增用户")
def create_user(
    payload: UserCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
):
    exists = db.scalar(select(User).where(User.username == payload.username))
    if exists:
        raise BizError(4090, f"用户名 {payload.username} 已存在", 409)
    row = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        real_name=payload.real_name,
        role=payload.role,
        station_code=payload.station_code,
        phone=payload.phone,
        status=payload.status,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    audit.write_operation(db, request, user, "create_user", payload.username, payload.model_dump(exclude={"password"}), {"id": row.id}, 0)
    return {"code": 0, "message": "ok", "data": UserBrief.model_validate(row).model_dump()}


@router.put("/users/{user_id}", summary="编辑用户")
def update_user(
    user_id: int,
    payload: UserUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
):
    row = db.get(User, user_id)
    if not row or row.is_deleted:
        raise BizError(4004, "用户不存在", 404)
    if row.id == user.id and payload.status == 0:
        raise BizError(4000, "不能禁用当前登录账号", 400)
    updates = payload.model_dump(exclude_unset=True)
    if "password" in updates:
        updates["password_hash"] = hash_password(updates.pop("password"))
    for key, value in updates.items():
        setattr(row, key, value)
    db.commit()
    db.refresh(row)
    audit.write_operation(db, request, user, "update_user", row.username, payload.model_dump(exclude={"password"}), {"id": row.id}, 0)
    return {"code": 0, "message": "ok", "data": UserBrief.model_validate(row).model_dump()}


@router.delete("/users/{user_id}", summary="删除用户（软删除）")
def delete_user(
    user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
):
    row = db.get(User, user_id)
    if not row or row.is_deleted:
        raise BizError(4004, "用户不存在", 404)
    if row.id == user.id:
        raise BizError(4000, "不能删除当前登录账号", 400)
    row.is_deleted = 1
    row.status = 0
    db.commit()
    audit.write_operation(db, request, user, "delete_user", row.username, {"user_id": user_id}, {"deleted": True}, 0)
    return {"code": 0, "message": "ok", "data": {"user_id": user_id, "deleted": True}}


@router.get("/audit-logs", summary="审计日志（人工审核 + 系统操作）")
def audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    action: str | None = None,
    biz_type: str | None = None,
    actor_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin", "approver")),
):
    review_stmt = select(ReviewLog)
    if action:
        review_stmt = review_stmt.where(ReviewLog.action == action)
    if biz_type:
        review_stmt = review_stmt.where(ReviewLog.biz_type == biz_type)
    if actor_id:
        review_stmt = review_stmt.where(ReviewLog.operator_id == actor_id)
    reviews = list(db.scalars(review_stmt.order_by(ReviewLog.id.desc()).limit(200)))
    op_stmt = select(OperationLog)
    if action:
        op_stmt = op_stmt.where(OperationLog.action == action)
    if actor_id:
        op_stmt = op_stmt.where(OperationLog.actor_id == actor_id)
    operations = list(db.scalars(op_stmt.order_by(OperationLog.id.desc()).limit(200)))

    merged = []
    for row in reviews:
        merged.append(
            {
                "source": "review",
                "time": fmt_dt(row.created_at),
                "action": row.action,
                "biz_type": row.biz_type,
                "target": row.biz_id,
                "operator_id": row.operator_id,
                "detail": f"{row.from_status or '-'} → {row.to_status or '-'}；{row.comment or ''}",
            }
        )
    for row in operations:
        merged.append(
            {
                "source": "operation",
                "time": fmt_dt(row.created_at),
                "action": row.action,
                "biz_type": "operation",
                "target": row.target,
                "operator_id": row.actor_id,
                "detail": f"trace={row.trace_id} result={row.result} latency={row.latency_ms or 0}ms",
            }
        )
    merged.sort(key=lambda item: item["time"] or "", reverse=True)
    total = len(merged)
    start = (page - 1) * page_size
    return {
        "code": 0,
        "message": "ok",
        "data": {"total": total, "page": page, "page_size": page_size, "list": merged[start : start + page_size]},
    }
