"""多智能体协同研判接口（公路养护运维语境，扩展能力）。

- POST /api/v1/agent/multi/ask  SSE 流式推送：协调派发 → 并行子 Agent → 共享事实板 → 审核汇总
- GET  /api/v1/agent/multi/runs  运行记录列表（非 admin 仅本人）
- GET  /api/v1/agent/multi/runs/{id}  父子运行链详情

与项目原有的单 Agent /agent/run 完全独立：工具层、权限层、失败处理、脱敏逻辑全部复用，
不引入新的数据写入能力。统一响应使用 app.core.errors.ok，鉴权使用 app.core.deps.get_current_user。
"""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import SessionLocal, get_db
from app.core.deps import get_current_user
from app.core.errors import CODE_FORBIDDEN, CODE_NOT_FOUND, BizError, ok
from app.models.entities import User
from app.models.multi_agent_entities import MultiAgentRun, MultiAgentStep
from app.services.multi_agent import MULTI_AGENT_TIMEOUT, Collaboration
from app.services.platform import resolve_llm

router = APIRouter(prefix="/agent/multi", tags=["多智能体协同研判"])

# 与项目内 SSE 端点一致的响应头
SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}


class MultiAgentRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500, description="研判问题")


def _json(value) -> str:
    return json.dumps(value, ensure_ascii=False)


def _sse(event: dict) -> str:
    """按 SSE 协议封装一帧：event 名为事件类型，data 为完整 JSON（含 type 字段）。

    格式严格为 `event: X\\ndata: {json}\\n\\n`，供前端按事件流逐段解析。
    """
    return f"event: {event.get('type', 'message')}\ndata: {json.dumps(event, ensure_ascii=False, default=str)}\n\n"


def _persist(user_id: int | None, question: str, collab: Collaboration,
             status: str, reason: str, error: str) -> int | None:
    """成功、部分成功、超时、异常、客户端中止一律留痕（不虚报状态）。"""
    db = SessionLocal()
    try:
        run = MultiAgentRun(
            user_id=user_id,
            question=question[:500],
            scenario=(collab.plan.get("scenario") or "")[:200] or None,
            plan=_json(collab.plan),
            plan_source=collab.plan_source,
            blackboard=_json(
                {
                    r: {k: v for k, v in e.items() if k != "citations"}
                    for r, e in collab.blackboard.items()
                }
            ),
            final_answer=collab.final_answer or None,
            status=status,
            termination_reason=reason,
            error_message=error[:1000] if error else None,
            agent_count=len(collab.steps),
            tool_calls=collab.tool_calls,
            elapsed_ms=collab.elapsed_ms(),
        )
        db.add(run)
        db.flush()
        parent_step_id = None
        for s in collab.steps:
            step = MultiAgentStep(
                run_id=run.id,
                parent_step_id=None if s["role"] == "coordinator" else parent_step_id,
                seq=s["seq"],
                agent_role=s["role"],
                agent_name=s["name"],
                phase=s["phase"],
                task=s["task"],
                depends_on=s["depends_on"],
                status=s["status"],
                tool_trace=s["tool_trace"],
                result_brief=s["result_brief"],
                citations=s["citations"],
                error=s["error"] or None,
                elapsed_ms=s["elapsed_ms"],
            )
            db.add(step)
            db.flush()
            if s["role"] == "coordinator":
                parent_step_id = step.id
        db.commit()
        return run.id
    except Exception:  # noqa: BLE001 - 落库失败不影响本次回答
        db.rollback()
        return None
    finally:
        db.close()


@router.post("/ask", summary="多智能体协同研判（SSE：协调派发 → 并行执行 → 事实板 → 审核汇总）")
async def multi_agent_ask(
    body: MultiAgentRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """多智能体协同研判：协调 Agent 派发 → 专业 Agent 分两波并行 → 审核 Agent 汇总。

    模型链路取 resolve_llm(db, "agent")；LLM 非流式，但每个阶段/角色完成都会推 SSE 事件。
    未配置模型时不直接返回错误：协调计划会降级为内置规则（plan_source=rule），各角色如实
    标注「模型不可用 / 未取到」，绝不把规则结果伪装成模型决策，也不伪造工具结果；
    相关 notice 由 Collaboration._coordinator 在编排流里推送。
    """
    cfg = resolve_llm(db, "agent")

    queue: asyncio.Queue = asyncio.Queue()

    def emit(event: dict):
        # put_nowait 是同步的：任务被取消时 finally 里仍能把事件与结束信号送出去
        queue.put_nowait(event)

    collab = Collaboration(body.question, cfg, user, emit)

    async def orchestrate():
        status, reason, error = "failed", "exception", ""
        try:
            result = await asyncio.wait_for(collab.run(), timeout=MULTI_AGENT_TIMEOUT)
            status, reason = result["status"], result["termination_reason"]
            # 最终答复已由审核汇总 Agent 分片推送，这里再推真实引用
            emit({"type": "citations", "citations": result["citations"]})
        except asyncio.TimeoutError:
            status, reason = "timeout", "timeout"
            error = (
                f"多智能体协同执行超时（总上限 {MULTI_AGENT_TIMEOUT}s）：审核汇总 Agent 未完成，"
                "本次没有最终结论；页面上已经出现的文字只是中断前的草稿"
            )
            emit({"type": "notice", "message": error})
            emit({"type": "error", "message": error})
        except asyncio.CancelledError:
            status, reason = "failed", "client_abort"
            error = "客户端中止了本次协同研判"
            raise
        except Exception as exc:  # noqa: BLE001
            status, reason = "failed", "exception"
            error = f"多智能体协同失败：{exc}"
            emit({"type": "notice", "message": error})
            emit({"type": "error", "message": error})
        finally:
            run_id = _persist(getattr(user, "id", None), body.question, collab, status, reason, error)
            try:
                emit(
                    {
                        "type": "done",
                        "run_id": run_id,
                        "status": status,
                        "termination_reason": reason,
                        "elapsed_ms": collab.elapsed_ms(),
                        "agent_count": len(collab.steps),
                        "tool_calls": collab.tool_calls,
                        "plan_source": collab.plan_source,
                        # 超时/异常/中止时，已推给前端的 answer 只是半成品，必须明确标注
                        "draft": reason in ("timeout", "exception", "client_abort"),
                    }
                )
            finally:
                queue.put_nowait(None)

    async def event_stream():
        task = asyncio.create_task(orchestrate())
        try:
            while True:
                event = await queue.get()
                if event is None:
                    break
                yield _sse(event)
            yield "data: [DONE]\n\n"
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(event_stream(), media_type="text/event-stream", headers=SSE_HEADERS)


def _run_dict(r: MultiAgentRun, with_detail: bool = False, db: Session | None = None) -> dict:
    def load(value, fallback):
        try:
            return json.loads(value or "null") or fallback
        except (json.JSONDecodeError, TypeError):
            return fallback

    item = {
        "id": r.id,
        "question": r.question,
        "scenario": r.scenario,
        "plan": load(r.plan, {}),
        "plan_source": r.plan_source,
        "blackboard": load(r.blackboard, {}),
        "final_answer": r.final_answer,
        "status": r.status,
        "termination_reason": r.termination_reason,
        "error_message": r.error_message,
        "agent_count": r.agent_count,
        "tool_calls": r.tool_calls,
        "elapsed_ms": r.elapsed_ms,
        "created_at": r.created_at.strftime("%Y-%m-%d %H:%M:%S") if r.created_at else None,
    }
    if with_detail and db is not None:
        rows = (
            db.query(MultiAgentStep)
            .filter(MultiAgentStep.run_id == r.id)
            .order_by(MultiAgentStep.seq, MultiAgentStep.id)
            .all()
        )
        item["steps"] = [
            {
                "id": s.id,
                "parent_step_id": s.parent_step_id,
                "seq": s.seq,
                "role": s.agent_role,
                "name": s.agent_name,
                "phase": s.phase,
                "task": s.task,
                "depends_on": [x for x in (s.depends_on or "").split(",") if x],
                "status": s.status,
                "tool_trace": load(s.tool_trace, []),
                "result_brief": s.result_brief,
                "citations": load(s.citations, []),
                "error": s.error,
                "elapsed_ms": s.elapsed_ms,
            }
            for s in rows
        ]
    return item


@router.get("/runs", summary="协同运行记录（非 admin 仅本人）")
def list_multi_agent_runs(
    limit: int = 20,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """运行记录：普通用户仅本人，admin 可见全部。"""
    limit = max(1, min(limit, 100))
    q = db.query(MultiAgentRun)
    if getattr(user, "role", None) != "admin":
        q = q.filter(MultiAgentRun.user_id == user.id)
    total = q.count()
    rows = q.order_by(MultiAgentRun.id.desc()).limit(limit).all()
    return ok({"total": total, "list": [_run_dict(r) for r in rows]})


@router.get("/runs/{run_id}", summary="父子运行链详情（可展开每个智能体的任务/工具/结论/依赖）")
def get_multi_agent_run(
    run_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """父子运行链详情：非 admin 仅可查看本人记录。"""
    r = db.query(MultiAgentRun).filter(MultiAgentRun.id == run_id).first()
    if not r:
        raise BizError(CODE_NOT_FOUND, "运行记录不存在", 404)
    if getattr(user, "role", None) != "admin" and r.user_id != user.id:
        raise BizError(CODE_FORBIDDEN, "无权查看他人的运行记录", 403)
    return ok(_run_dict(r, with_detail=True, db=db))
