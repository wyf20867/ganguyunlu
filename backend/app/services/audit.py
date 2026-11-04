"""审计日志、幂等键。"""
from __future__ import annotations

import json
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.logging_setup import TRACE_HEADER
from app.models.entities import IdempotencyKey, OperationLog, ReviewLog, User


def write_operation(
    db: Session,
    request: Request,
    actor: User | None,
    action: str,
    target: str | None,
    payload: Any,
    response: Any,
    latency_ms: int | None = None,
    result: int = 0,
) -> None:
    trace_id = getattr(request.state, "trace_id", None) or request.headers.get(TRACE_HEADER, "-")
    db.add(
        OperationLog(
            trace_id=trace_id,
            actor_id=actor.id if actor else None,
            action=action,
            target=target,
            request=_safe(payload),
            response=_safe(response),
            latency_ms=latency_ms,
            result=result,
        )
    )
    db.commit()


def _safe(value: Any, limit: int = 1200) -> Any:
    try:
        text = json.dumps(value, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        text = str(value)
    if len(text) > limit:
        return {"truncated": text[:limit]}
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {"text": text}


def write_review(
    db: Session,
    biz_type: str,
    biz_id: str,
    action: str,
    from_status: str | None,
    to_status: str | None,
    operator_id: int,
    comment: str | None = None,
) -> None:
    db.add(
        ReviewLog(
            biz_type=biz_type,
            biz_id=biz_id,
            action=action,
            from_status=from_status,
            to_status=to_status,
            operator_id=operator_id,
            comment=comment,
        )
    )
    db.commit()


def cached_idempotent(db: Session, request: Request, scope: str) -> JSONResponse | None:
    key = request.headers.get("Idempotency-Key")
    if not key:
        return None
    row = db.scalar(select(IdempotencyKey).where(IdempotencyKey.idem_key == f"{scope}:{key}"))
    if row:
        return JSONResponse(content=row.response, status_code=row.status_code)
    return None


def store_idempotent(db: Session, request: Request, scope: str, payload: dict, status_code: int = 200) -> None:
    key = request.headers.get("Idempotency-Key")
    if not key:
        return
    try:
        # 响应体可能含 datetime/Decimal，先转成 JSON 安全结构再入库，
        # 否则写 t_idempotency.response(JSON) 会抛 TypeError 让正常请求变成 500。
        safe_payload = json.loads(json.dumps(payload, ensure_ascii=False, default=str))
    except (TypeError, ValueError):
        safe_payload = {"code": -1, "message": "幂等响应序列化失败", "data": None}
    try:
        db.add(
            IdempotencyKey(
                idem_key=f"{scope}:{key}",
                scope=scope,
                response=safe_payload,
                status_code=status_code,
            )
        )
        db.commit()
    except IntegrityError:
        db.rollback()
