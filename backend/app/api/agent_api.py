"""Agent 智能助手接口：运行、运行记录、工具清单。"""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import get_current_user
from app.core.errors import BizError
from app.models.entities import AgentRun, AgentStep, User
from app.schemas import AgentRunRequest
from app.services import agent, audit, llm

router = APIRouter(prefix="/agent", tags=["Agent 智能助手"])


@router.get("/model-health", summary="Agent 链路自检（qwen-plus 主链路 + Ollama 兜底）")
def model_health(
    deep: bool = Query(True, description="是否执行轻量补全测试"),
    user: User = Depends(get_current_user),
):
    """分别检查 Agent 主模型与兜底模型；未配置/不可达时返回明确状态（code 恒为 0），不抛异常。"""
    primary = llm.health_check(settings.agent_llm, deep=deep)
    fallback = llm.health_check(settings.agent_fallback_llm, deep=deep)
    if primary["status"] == "ok":
        active = f"llm:{settings.agent_llm.model}"
    elif fallback["status"] == "ok":
        active = f"llm:{settings.agent_fallback_llm.model}"
    else:
        active = "local"
    data = {
        **primary,
        "label": "agent",
        "primary": primary,
        "fallback": fallback,
        "active": active,
        "degraded": active != f"llm:{settings.agent_llm.model}",
    }
    return {"code": 0, "message": "ok", "data": data}


@router.get("/tools", summary="可用工具与权限")
def list_tools(user: User = Depends(get_current_user)):
    primary = settings.agent_llm
    fallback = settings.agent_fallback_llm
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "planner": "llm" if primary.enabled else "local",
            "llm_enabled": primary.enabled,
            "llm_provider": llm.provider(primary),
            "llm_model": primary.model or None,
            "llm_api_key_set": primary.key_set,
            "fallback_llm": {
                "enabled": fallback.enabled,
                "provider": llm.provider(fallback) if fallback.enabled else None,
                "model": fallback.model or None,
            },
            "max_steps": settings.agent_max_steps,
            "tool_timeout_seconds": settings.agent_tool_timeout,
            "total_timeout_seconds": settings.agent_total_timeout,
            "llm_total_timeout_seconds": settings.agent_llm_total_timeout,
            "tools": [
                {
                    "name": name,
                    "description": meta["description"],
                    "parameters": meta["parameters"],
                    "roles": sorted(meta["roles"]),
                    "allowed": user.role in meta["roles"],
                }
                for name, meta in agent.TOOLS.items()
            ],
        },
    }


def _plan_detail(plan_source: str) -> tuple[str | None, str | None]:
    """从 plan_source（llm:qwen-plus / llm:qwen3:1.7b / local）反推模型与通道。"""
    if not plan_source.startswith("llm:"):
        return None, None
    model = plan_source.split(":", 1)[1]
    cfg = settings.agent_llm if settings.agent_llm.model == model else settings.agent_fallback_llm
    return model, llm.provider(cfg)


_SECRET_PATTERNS = (
    (re.compile(r"sk-[A-Za-z0-9_\-]{6,}"), "sk-***"),
    (re.compile(r"(?i)\b(api[_-]?key|token|password|secret|authorization)\b\s*[=:]\s*['\"]?([^\s'\",}]+)"), r"\1=***"),
    (re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{6,}"), "Bearer ***"),
)


def _scrub(value: object) -> object:
    """递归脱敏：运行记录对外展示前去掉 key/token/password 等敏感串。"""
    if isinstance(value, str):
        for pattern, replacement in _SECRET_PATTERNS:
            value = pattern.sub(replacement, value)
        return value
    if isinstance(value, dict):
        return {key: _scrub(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_scrub(item) for item in value]
    return value


def _run_dict(db: Session, run: AgentRun, with_steps: bool = False) -> dict:
    model, provider = _plan_detail(run.planner)
    data = {
        "run_no": run.run_no,
        "actor_id": run.actor_id,
        "query": run.query,
        "planner": run.planner,
        "plan_source": run.planner,
        "llm_model": model,
        "llm_provider": provider,
        "model": model,
        "status": run.status,
        "answer": _scrub(run.answer),
        "citations": run.citations,
        "steps_count": run.steps_count,
        "max_steps": run.max_steps,
        "duration_ms": run.duration_ms,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "error_message": _scrub(run.error_message),
        "stop_reason": run.stop_reason,
    }
    if with_steps:
        steps = list(
            db.scalars(select(AgentStep).where(AgentStep.run_id == run.id).order_by(AgentStep.step_index))
        )
        data["steps"] = [
            {
                "step_index": step.step_index,
                "tool_name": step.tool_name,
                "tool_input": _scrub(step.tool_input),
                "tool_output": _scrub(step.tool_output),
                "status": step.status,
                "error_message": _scrub(step.error_message),
                "latency_ms": step.latency_ms,
            }
            for step in steps
        ]
    return data


@router.post("/run", summary="执行 Agent 任务（工具 + 多步 + 可观测 + Agentic RAG）")
def run(
    payload: AgentRunRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cached = audit.cached_idempotent(db, request, "agent.run")
    if cached:
        return cached
    rag_mode = getattr(payload, "rag_mode", None)
    data = agent.run_agent(db, payload.query, user, payload.max_steps, force_local=payload.force_local, rag_mode=rag_mode)
    audit.write_operation(
        db, request, user, "agent_run", data["run_no"], payload.model_dump(), data, 0 if data["status"] == 0 else 1
    )
    payload_out = {"code": 0, "message": "ok", "data": data}
    audit.store_idempotent(db, request, "agent.run", payload_out)
    return payload_out


@router.get("/runs", summary="Agent 运行记录（管理员可见全部，其他角色仅本人）")
def list_runs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(AgentRun)
    if user.role != "admin":
        # 运行记录含用户提问与业务查询结果，属个人数据：非管理员只能看到自己的运行
        stmt = stmt.where(AgentRun.actor_id == user.id)
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    rows = list(db.scalars(stmt.order_by(AgentRun.id.desc()).offset((page - 1) * page_size).limit(page_size)))
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "total": total,
            "page": page,
            "page_size": page_size,
            "scope": "all" if user.role == "admin" else "self",
            "list": [_run_dict(db, row) for row in rows],
        },
    }


@router.get("/runs/{run_no}", summary="运行详情（含每一步工具参数与结果）")
def run_detail(run_no: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.scalar(select(AgentRun).where(AgentRun.run_no == run_no))
    if not row:
        raise BizError(4004, "运行记录不存在", 404)
    if user.role != "admin" and row.actor_id != user.id:
        raise BizError(4030, "无权查看他人的 Agent 运行记录", 403)
    return {"code": 0, "message": "ok", "data": _run_dict(db, row, with_steps=True)}