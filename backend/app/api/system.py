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

# ---- 审计日志中文文案（历史数据存的是英文动作码，统一在此翻译，不改库） ----
ACTION_LABELS = {
    "login": "用户登录",
    "agent_run": "智能问答",
    "delete_session": "删除问答会话",
    "create_inspection": "新增巡查记录",
    "extract": "智能抽取",
    "upload_track": "上传轨迹文件",
    "upload_photos": "上传现场照片",
    "attach": "挂接路段单元",
    "confirm": "确认入库",
    "reject": "退回记录",
    "delete_inspection": "删除巡查记录",
    "suggest": "生成养护建议",
    "review_plan": "复核养护计划",
    "approve": "审核通过",
    "force_manual": "强制人工复核",
    "create_work_order": "新建工单",
    "work_order_status": "更新工单状态",
    "export": "导出报表",
    "create_user": "新增用户",
    "update_user": "编辑用户",
    "delete_user": "删除用户",
}
BIZ_TYPE_LABELS = {
    "operation": "系统操作",
    "plan": "养护计划",
    "record": "巡查记录",
    "inspection": "巡查记录",
    "work_order": "工单",
    "user": "用户管理",
    "knowledge": "知识库",
}
STATUS_LABELS = {"0": "待确认", "1": "已确认", "2": "已派工", "3": "已驳回"}
RESULT_LABELS = {0: "成功", 1: "失败", 2: "权限不足"}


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
    # 操作人 ID → 姓名/账号，避免审计表里只显示数字
    actor_ids = {row.operator_id for row in reviews} | {row.actor_id for row in operations}
    actor_names = {
        uid: (real_name or username)
        for uid, username, real_name in db.execute(select(User.id, User.username, User.real_name).where(User.id.in_(actor_ids)))
    } if actor_ids else {}

    def _status_text(value) -> str:
        if value is None or value == "":
            return "无"
        return STATUS_LABELS.get(str(value), str(value))

    for row in reviews:
        parts = [f"状态：{_status_text(row.from_status)} → {_status_text(row.to_status)}"]
        if row.comment:
            parts.append(f"备注：{row.comment}")
        merged.append(
            {
                "source": "review",
                "time": fmt_dt(row.created_at),
                "action": row.action,
                "action_label": ACTION_LABELS.get(row.action, row.action),
                "biz_type": row.biz_type,
                "biz_type_label": BIZ_TYPE_LABELS.get(row.biz_type, row.biz_type or "—"),
                "target": row.biz_id,
                "operator_id": row.operator_id,
                "operator_name": actor_names.get(row.operator_id, "未知用户"),
                "detail": "｜".join(parts),
            }
        )
    for row in operations:
        merged.append(
            {
                "source": "operation",
                "time": fmt_dt(row.created_at),
                "action": row.action,
                "action_label": ACTION_LABELS.get(row.action, row.action),
                "biz_type": "operation",
                "biz_type_label": "系统操作",
                "target": row.target,
                "operator_id": row.actor_id,
                "operator_name": actor_names.get(row.actor_id, "未知用户"),
                "detail": (
                    f"追踪号：{row.trace_id}｜结果：{RESULT_LABELS.get(row.result, '未知')}"
                    f"｜耗时：{row.latency_ms or 0} 毫秒"
                ),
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
