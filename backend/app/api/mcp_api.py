"""MCP 路由：标准 Streamable HTTP 协议端点 + 可视化演示/管理接口 + 经 MCP 的 SSE 问答。

协议端点 `POST /api/v1/mcp` 遵循 MCP Streamable HTTP 规范：
- JSON-RPC 2.0 单条或批量请求，支持通知（202 无响应体）
- initialize 分配 `Mcp-Session-Id`，后续请求带回；DELETE 结束会话
- 响应支持 application/json 与 text/event-stream；GET 建立 SSE 通知通道
- 鉴权复用项目 JWT，工具执行仍受当前账号的角色权限约束

注意：`POST /mcp` 按 MCP 规范必须返回**裸 JSON-RPC 报文**，因此不套 `ok()`；
其余 `/mcp/*` 管理接口统一返回 `ok(data)`，异常统一 `raise BizError(code, msg, http_status)`。

其余接口全部通过真实 MCP Client 完整握手后取工具/资源/提示词，前端可逐帧查看
JSON-RPC 报文，而不是只看一个「成功」提示。
"""
from __future__ import annotations

import json
import time
from types import SimpleNamespace
from typing import Any

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_roles
from app.core.errors import BizError, ok
from app.mcp import protocol as P
from app.mcp.client import HttpTransport, InProcessTransport, MCPClient, StdioTransport
from app.mcp.registry import MCP_TOOLS, PROMPTS, RESOURCES, RESOURCE_TEMPLATES
from app.mcp.server import MCPContext, server
from app.models.entities import User
from app.services import llm
from app.services.agent import TOOLS
from app.services.platform import resolve_llm

router = APIRouter(prefix="/mcp", tags=["MCP 协议服务"])

SSE_HEADERS = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
MCP_ROLES = P.ROLES
ENDPOINT = "/api/v1/mcp"


def _sse_line(payload: Any) -> str:
    """一条 SSE data 帧（纯 data: 行，前端 fetch + getReader 按 \\n\\n 切分解析）。"""
    return "data: " + json.dumps(payload, ensure_ascii=False, default=str) + "\n\n"


async def _sse_stream(payloads: Any):
    """POST /mcp 的 SSE 响应：把一条或一批 JSON-RPC 响应逐帧下发。"""
    items = payloads if isinstance(payloads, list) else [payloads]
    for item in items:
        yield _sse_line(item)


def _client_for(transport: str, user: User, request: Request) -> MCPClient:
    """按传输方式创建真实 MCP Client（都会走完整握手，不做假 MCP）。"""
    if transport == "http":
        auth = request.headers.get("authorization", "")
        token = auth[7:] if auth.lower().startswith("bearer ") else ""
        endpoint = str(request.base_url).rstrip("/") + ENDPOINT
        return MCPClient(HttpTransport(endpoint, token=token, timeout=30))
    if transport == "stdio":
        # 真实拉起独立子进程；身份经环境变量注入，角色过滤与 HTTP/inprocess 同口径
        return MCPClient(StdioTransport(user=user))
    if transport == "inprocess":
        return MCPClient(InProcessTransport(user=user))
    raise BizError(4000, f"不支持的传输方式：{transport}（可用 inprocess / http / stdio）", 400)


# ---------------------------------------------------------------------------
# 标准 MCP Streamable HTTP 端点（按规范返回裸 JSON-RPC，不套统一响应体）
# ---------------------------------------------------------------------------
@router.post("")
async def mcp_endpoint(request: Request, user: User = Depends(get_current_user)):
    try:
        body = await request.json()
    except Exception:  # noqa: BLE001
        return JSONResponse(
            P.error_result(None, P.PARSE_ERROR, "请求体不是合法 JSON"), status_code=400
        )

    messages = body if isinstance(body, list) else [body]
    session_id = request.headers.get("Mcp-Session-Id")
    ctx = MCPContext(
        transport="streamable-http",
        session=P.sessions.get(session_id),
        user=user,
        base_url=str(request.base_url),
    )

    responses: list[dict] = []
    new_session_id: str | None = None
    for message in messages:
        if isinstance(message, dict) and message.get("method") == "initialize":
            ctx.session = None  # initialize 必须分配新会话
        response = server.dispatch(message, ctx)
        if ctx.session is not None:
            new_session_id = ctx.session.id
        if response is not None:
            responses.append(response)

    headers: dict[str, str] = {}
    if new_session_id:
        headers["Mcp-Session-Id"] = new_session_id

    if not responses:
        # 通知类消息按规范返回 202 Accepted，无响应体
        return Response(status_code=202, headers=headers)

    accept = request.headers.get("accept", "")
    want_sse = "text/event-stream" in accept and "application/json" not in accept
    if want_sse or isinstance(body, list):
        payload = responses if isinstance(body, list) else responses[0]
        return StreamingResponse(
            _sse_stream(payload),
            media_type="text/event-stream",
            headers={**headers, **SSE_HEADERS},
        )

    payload = responses[0] if not isinstance(body, list) else responses
    return JSONResponse(payload, headers=headers)


@router.get("")
async def mcp_sse_channel(request: Request, _: User = Depends(get_current_user)):
    """GET 建立服务端→客户端 SSE 通知通道（本 Server 不主动推送业务消息）。"""
    session_id = request.headers.get("Mcp-Session-Id")

    async def channel():
        yield "retry: 5000\n\n"
        yield _sse_line({
            "jsonrpc": "2.0",
            "method": "notifications/message",
            "params": {
                "level": "info",
                "logger": P.SERVER_NAME,
                "data": f"SSE 通知通道已建立；工具调用请使用 POST {ENDPOINT}",
            },
        })

    headers = dict(SSE_HEADERS)
    if session_id:
        headers["Mcp-Session-Id"] = session_id
    return StreamingResponse(channel(), media_type="text/event-stream", headers=headers)


@router.delete("")
def mcp_close_session(request: Request, _: User = Depends(get_current_user)):
    """DELETE 结束会话（MCP 会话生命周期）。"""
    session_id = request.headers.get("Mcp-Session-Id")
    closed = P.sessions.delete(session_id) if session_id else False
    return ok({"closed": closed, "session_id": session_id})


# ---------------------------------------------------------------------------
# 演示 / 管理接口：全部走真实 MCP Client 握手
# ---------------------------------------------------------------------------
@router.get("/status")
def mcp_status(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """服务端能力、会话与协议追踪概览（db 为统一依赖，本接口不查业务表）。"""
    data = server.describe("streamable-http")
    data["sessions"] = P.sessions.list()
    data["trace_frames"] = len(P.sessions.recent_trace(limit=P.TRACE_LIMIT))
    data["endpoint"] = ENDPOINT
    data["stdio_entry"] = "backend/scripts/mcp_stdio_server.py"  # 独立 stdio 进程入口脚本
    return ok(data)


@router.get("/tools")
def mcp_tools(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """完整握手后按当前角色发现工具（tools/list 已按角色过滤）。"""
    client = _client_for("inprocess", user, request)
    try:
        client.initialize()
        tools = client.list_tools()
        return ok({"tools": tools, "handshake": client.summary()})
    finally:
        client.close()


@router.get("/resources")
def mcp_resources(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    client = _client_for("inprocess", user, request)
    try:
        client.initialize()
        return ok({
            "resources": client.list_resources(),
            "templates": client.list_resource_templates(),
            "handshake": client.summary(),
        })
    finally:
        client.close()


@router.get("/prompts")
def mcp_prompts(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    client = _client_for("inprocess", user, request)
    try:
        client.initialize()
        return ok({"prompts": client.list_prompts(), "handshake": client.summary()})
    finally:
        client.close()


class InvokeIn(BaseModel):
    tool: str = Field(default="query_route_health", description="要调用的工具名")
    arguments: dict = Field(default_factory=dict, description="工具参数")
    transport: str = Field(default="inprocess", description="inprocess / http / stdio")


@router.post("/invoke")
def mcp_invoke(
    body: InvokeIn,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """完整客户端握手：initialize → initialized → tools/list → ping → tools/call。"""
    if body.tool not in [t["name"] for t in MCP_TOOLS]:
        raise BizError(4000, f"未知工具：{body.tool}", 400)
    allowed = (TOOLS.get(body.tool) or {}).get("roles") or set()
    if allowed and user.role not in allowed:
        raise BizError(4030, f"当前角色 {user.role} 无权调用工具 {body.tool}", 403)

    t0 = time.perf_counter()
    client = _client_for(body.transport, user, request)
    try:
        initialized = client.initialize()
        tools = client.list_tools()
        client.ping()
        result = client.call_tool(body.tool, body.arguments)
        return ok({
            "transport": body.transport,
            "elapsed_ms": int((time.perf_counter() - t0) * 1000),
            "initialized": initialized,
            "discovered_tools": [t["name"] for t in tools],
            "result": result,
            "handshake": client.summary(),
        })
    except P.RpcError as exc:
        raise BizError(4000, f"MCP {exc.code}: {exc.message}", 400) from exc
    except Exception as exc:  # noqa: BLE001 —— stdio 进程异常 / http 自请求失败等都给明确错误
        raise BizError(4000, f"MCP 客户端握手失败：{type(exc).__name__}: {exc}", 400) from exc
    finally:
        client.close()


class ResourceIn(BaseModel):
    uri: str


@router.post("/resources/read")
def mcp_read_resource(
    body: ResourceIn,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    client = _client_for("inprocess", user, request)
    try:
        client.initialize()
        result = client.read_resource(body.uri)
        return ok({"uri": body.uri, "result": result, "handshake": client.summary()})
    except P.RpcError as exc:
        raise BizError(4000, f"MCP {exc.code}: {exc.message}", 400) from exc
    finally:
        client.close()


class PromptIn(BaseModel):
    name: str
    arguments: dict = Field(default_factory=dict)


@router.post("/prompts/get")
def mcp_get_prompt(
    body: PromptIn,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    client = _client_for("inprocess", user, request)
    try:
        client.initialize()
        result = client.get_prompt(body.name, body.arguments)
        return ok({"name": body.name, "result": result, "handshake": client.summary()})
    except P.RpcError as exc:
        raise BizError(4000, f"MCP {exc.code}: {exc.message}", 400) from exc
    finally:
        client.close()


@router.get("/trace")
def mcp_trace(
    limit: int = 60,
    session_id: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles(*MCP_ROLES)),
):
    """协议追踪帧：显式角色白名单，防止未来新增角色越权读取全局协议帧。"""
    return ok({
        "frames": P.sessions.recent_trace(min(max(limit, 1), P.TRACE_LIMIT), session_id),
        "sessions": P.sessions.list(),
    })


@router.get("/meta")
def mcp_meta(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """静态清单，前端首屏不用等握手即可渲染。"""
    return ok({
        "tools": MCP_TOOLS,
        "resources": RESOURCES,
        "templates": RESOURCE_TEMPLATES,
        "prompts": PROMPTS,
        "capabilities": P.SERVER_CAPABILITIES,
        "server": P.SERVER_INFO,
        "versions": list(P.SUPPORTED_PROTOCOL_VERSIONS),
        "roles": list(MCP_ROLES),
        "endpoint": ENDPOINT,
    })


# ---------------------------------------------------------------------------
# 智能体「经 MCP 问答」：本模块自带的轻量 SSE 问答链路
#
# 甘谷云路原有 Agent 主链路（/agent/run、/agent/run/stream）不支持 tool_source=mcp，
# 且本任务不允许修改已有文件，因此这里自带一条最小但真实的链路：
#   MCP 完整握手 → tools/list（按角色）→ mcp_tools_to_openai → llm.chat(function calling)
#   → 每次工具调用走 MCP tools/call（execute_tool）→ SSE 逐事件下发
# SSE 事件：mcp / tool / answer / done / error，最后 data: [DONE]，与前端解析一致。
# ---------------------------------------------------------------------------
class AskIn(BaseModel):
    question: str = Field(default="", max_length=500, description="需要查业务数据的道路运维问题")
    max_steps: int = Field(default=5, ge=1, le=8, description="最多工具轮数")


@router.post("/ask")
def mcp_ask(
    body: AskIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    question = (body.question or "").strip()
    if not question:
        raise BizError(4000, "question 不能为空", 400)

    # 在同步端点里解析配置并抽出普通字段：SSE 生成器执行期间不再持有 db / ORM 对象
    cfg = resolve_llm(db, "agent")
    actor = SimpleNamespace(
        id=int(user.id),
        username=user.username,
        real_name=user.real_name,
        role=user.role,
        status=user.status,
    )
    max_steps = body.max_steps

    def generate():
        client = MCPClient(InProcessTransport(user=actor))
        tool_calls = 0
        try:
            client.initialize()
            tools = client.list_tools()
            yield _sse_line({
                "type": "mcp",
                "protocol_version": client.protocol_version,
                "transport": client.transport.name,
                "tools": [t.get("name") for t in tools],
                "session_id": client.session_id,
            })

            if not llm.available(cfg):
                yield _sse_line({
                    "type": "error",
                    "message": "未配置可用大模型（请在「模型服务管理」设置默认服务商，或配置 .env 的 AGENT_LLM_*）；本次仅完成 MCP 握手",
                })
                yield _sse_line({
                    "type": "done", "status": "skipped", "termination_reason": "LLM 未配置",
                    "tool_calls": 0, "tool_source": "mcp",
                })
                return

            specs = P.mcp_tools_to_openai(tools)
            messages: list[dict[str, Any]] = [
                {
                    "role": "system",
                    "content": (
                        "你是甘谷县道路智慧运维平台的 MCP 智能助手。只能通过下面列出的 MCP 工具获取事实，"
                        "禁止编造路况数据、巡查记录或规范条号；工具清单来自 MCP tools/list 且已按当前角色过滤。"
                        "涉及规范依据优先用 search_knowledge_rag；先给结论再给关键数据，"
                        "回答不超过 200 字，引用注明来源。工具失败时如实说明信息不足。"
                    ),
                },
                {"role": "user", "content": question},
            ]
            answer = ""
            termination = "正常结束"

            for round_no in range(1, max_steps + 1):
                response = llm.chat(
                    cfg, messages, tools=specs, temperature=0,
                    timeout=min(float(cfg.timeout), 60.0),
                )
                if not response:
                    termination = "模型调用超时或不可达"
                    yield _sse_line({"type": "error", "message": termination})
                    break
                message = (response.get("choices") or [{}])[0].get("message") or {}
                calls = message.get("tool_calls") or []
                content = (message.get("content") or "").strip()
                if not calls:
                    answer = content
                    break
                messages.append({"role": "assistant", "content": content or "", "tool_calls": calls})
                for call in calls:
                    fn = call.get("function") or {}
                    name = str(fn.get("name") or "").strip()
                    raw = fn.get("arguments")
                    try:
                        args = json.loads(raw) if isinstance(raw, str) else (raw or {})
                        if not isinstance(args, dict):
                            args = {}
                    except json.JSONDecodeError:
                        args = {}
                    tool_calls += 1
                    yield _sse_line({
                        "type": "tool", "round": round_no, "name": name, "source": "mcp",
                    })
                    try:
                        result = client.call_tool(name, args)  # 走 MCP tools/call → execute_tool
                    except P.RpcError as exc:
                        result = {"error": exc.message}
                    payload = json.dumps(result, ensure_ascii=False, default=str)[:3000]
                    messages.append({
                        "role": "tool",
                        "tool_call_id": call.get("id") or f"call_{round_no}_{tool_calls}",
                        "tool_name": name,
                        "name": name,
                        "content": payload,
                    })
            else:
                termination = f"已达到最大工具轮数 {max_steps}"

            if not answer:
                if termination == "正常结束":
                    termination = "模型未返回最终回答"
                yield _sse_line({"type": "error", "message": termination})
                yield _sse_line({
                    "type": "answer",
                    "content": "未能生成最终总结，请到「协议追踪 Trace」查看各工具的真实返回。",
                })
            else:
                yield _sse_line({"type": "answer", "content": answer})
            yield _sse_line({
                "type": "done",
                "status": "ok" if termination == "正常结束" else "partial",
                "termination_reason": termination,
                "tool_calls": tool_calls,
                "tool_source": "mcp",
                "session_id": client.session_id,
            })
        except Exception as exc:  # noqa: BLE001 —— 流式过程任何异常都以 error 事件收尾，不挂起
            yield _sse_line({"type": "error", "message": f"{type(exc).__name__}: {exc}"})
            yield _sse_line({
                "type": "done", "status": "error", "termination_reason": "异常",
                "tool_calls": tool_calls, "tool_source": "mcp",
            })
        finally:
            client.close()
        yield "data: [DONE]\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream", headers=dict(SSE_HEADERS))
