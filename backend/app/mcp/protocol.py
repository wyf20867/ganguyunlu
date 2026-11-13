"""MCP 协议核心：JSON-RPC 2.0 消息、能力声明、会话与协议追踪。

按 Model Context Protocol 规范手写一层传输无关的协议实现，不依赖第三方 MCP SDK：
- stdio / Streamable HTTP / 进程内三种传输共用同一套 JSON-RPC 消息处理
- 生命周期：initialize → notifications/initialized → 正常方法调用
- 会话管理：Mcp-Session-Id、日志级别、资源订阅、握手与调用追踪

设计原则：这一层只负责「协议」，不碰业务；工具执行、角色权限与数据源复用
`app/services/agent.py`（TOOLS / execute_tool），避免把 MCP 变成另一套实现。
会话与 trace 都是进程内内存结构，不落库、不新增表。
"""
from __future__ import annotations

import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

DEFAULT_PROTOCOL_VERSION = "2025-06-18"
SUPPORTED_PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
SERVER_NAME = "ganguyunlu-mcp"
SERVER_VERSION = "1.0.0"

# 甘谷云路业务系统的四种角色；MCP 工具按此过滤（与 app.services.agent.TOOLS[*]["roles"] 同源）
ROLES = ("admin", "technician", "approver", "viewer")

SERVER_CAPABILITIES: dict[str, Any] = {
    "tools": {"listChanged": False},
    "resources": {"subscribe": True, "listChanged": False},
    "prompts": {"listChanged": False},
    "logging": {},
    "completion": {},
}

SERVER_INFO = {"name": SERVER_NAME, "version": SERVER_VERSION}

INSTRUCTIONS = (
    "甘谷云路 MCP Server：把道路智慧运维平台的 10 个只读工具（路况/PCI、巡查记录、"
    "路段单元、闭环指标、规范检索、天气与联网搜索）、路线台账/巡查记录/工单/规范条文/PCI 指标等"
    "只读资源，以及养护研判提示词模板，以 MCP 原语暴露给任意兼容客户端。"
    "工具全部只读，按当前账号角色过滤后可见；调用时沿用主链路的角色权限与参数校验，"
    "失败返回 isError=true，不伪造数据。"
)

# JSON-RPC 2.0 标准错误码
PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
INVALID_PARAMS = -32602
INTERNAL_ERROR = -32603

TRACE_LIMIT = 200  # 每个会话保留的最近协议帧数（内存，仅用于演示与排错）
MAX_SESSIONS = 50  # 内存会话上限，超出淘汰最旧的（避免长期运行无限增长）


class RpcError(Exception):
    """带 JSON-RPC 错误码的协议异常。"""

    def __init__(self, code: int, message: str, data: Any = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.data = data


def ok_result(msg_id: Any, result: Any) -> dict:
    """构造一条 JSON-RPC 2.0 成功响应。"""
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def error_result(msg_id: Any, code: int, message: str, data: Any = None) -> dict:
    """构造一条 JSON-RPC 2.0 错误响应。"""
    err: dict[str, Any] = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "id": msg_id, "error": err}


def is_notification(message: Any) -> bool:
    """通知类消息：有 method、无 id，按规范不回复。"""
    return isinstance(message, dict) and "method" in message and "id" not in message


def is_valid_request(message: Any) -> bool:
    """最小合法性校验：jsonrpc=2.0 且 method 为字符串。"""
    return (
        isinstance(message, dict)
        and message.get("jsonrpc") == "2.0"
        and isinstance(message.get("method"), str)
    )


def negotiate_version(requested: Any) -> str:
    """客户端协议版本在支持列表内则回声，否则返回服务端默认版本（规范要求）。"""
    return requested if requested in SUPPORTED_PROTOCOL_VERSIONS else DEFAULT_PROTOCOL_VERSION


def openai_schemas_to_mcp(schemas: list[dict]) -> list[dict]:
    """把 OpenAI function calling 的 tools 数组转成 MCP tools/list 的 Tool 结构。"""
    tools = []
    for item in schemas:
        fn = item.get("function") or {}
        tools.append({
            "name": fn.get("name"),
            "description": fn.get("description", ""),
            "inputSchema": fn.get("parameters") or {"type": "object", "properties": {}},
            "annotations": {"readOnlyHint": True, "openWorldHint": False},
        })
    return tools


def mcp_tools_to_openai(tools: list[dict]) -> list[dict]:
    """把 MCP tools/list 的结果转回 OpenAI function calling 格式，供模型自主选择。

    智能体「经 MCP 问答」链路用得到：工具清单来自 MCP 握手，再交给 llm.chat。
    """
    return [
        {
            "type": "function",
            "function": {
                "name": t.get("name"),
                "description": t.get("description", ""),
                "parameters": t.get("inputSchema") or {"type": "object", "properties": {}},
            },
        }
        for t in tools
        if t.get("name")
    ]


@dataclass
class Session:
    """一次 MCP 会话（initialize 分配，DELETE 结束）。"""

    id: str
    protocol_version: str
    client_info: dict = field(default_factory=dict)
    client_capabilities: dict = field(default_factory=dict)
    initialized: bool = False
    log_level: str = "info"
    subscriptions: set[str] = field(default_factory=set)
    created_at: float = field(default_factory=time.time)
    trace: list[dict] = field(default_factory=list)

    def summary(self) -> dict:
        return {
            "session_id": self.id,
            "protocol_version": self.protocol_version,
            "client": self.client_info,
            "initialized": self.initialized,
            "log_level": self.log_level,
            "subscriptions": sorted(self.subscriptions),
            "frames": len(self.trace),
            "created_at": self.created_at,
        }


class SessionStore:
    """进程内会话表。生产环境应换 Redis，但单进程演示足够且避免引入新依赖。"""

    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}
        self._global_trace: list[dict] = []
        self._lock = threading.Lock()

    def create(self, protocol_version: str, client_info: dict | None = None,
               client_capabilities: dict | None = None) -> Session:
        with self._lock:
            session = Session(
                id=uuid.uuid4().hex,
                protocol_version=protocol_version,
                client_info=client_info or {},
                client_capabilities=client_capabilities or {},
            )
            self._sessions[session.id] = session
            if len(self._sessions) > MAX_SESSIONS:
                oldest = sorted(self._sessions.values(), key=lambda s: s.created_at)[
                    :len(self._sessions) - MAX_SESSIONS
                ]
                for s in oldest:
                    self._sessions.pop(s.id, None)
            return session

    def get(self, session_id: str | None) -> Session | None:
        if not session_id:
            return None
        with self._lock:
            return self._sessions.get(session_id)

    def get_or_create(self, session_id: str | None, protocol_version: str | None = None) -> Session:
        found = self.get(session_id)
        return found or self.create(protocol_version or DEFAULT_PROTOCOL_VERSION)

    def delete(self, session_id: str) -> bool:
        with self._lock:
            return self._sessions.pop(session_id, None) is not None

    def list(self) -> list[dict]:
        with self._lock:
            return [s.summary() for s in self._sessions.values()]

    def record(self, session: Session | None, frame: dict) -> None:
        """记录一帧协议报文（请求或响应），供前端展示真实握手过程。"""
        frame.setdefault("ts", round(time.time(), 3))
        with self._lock:
            if session is not None:
                session.trace.append(frame)
                if len(session.trace) > TRACE_LIMIT:
                    del session.trace[:-TRACE_LIMIT]
            self._global_trace.append(dict(frame, session_id=session.id if session else None))
            if len(self._global_trace) > TRACE_LIMIT:
                del self._global_trace[:-TRACE_LIMIT]

    def recent_trace(self, limit: int = 60, session_id: str | None = None) -> list[dict]:
        with self._lock:
            if session_id:
                s = self._sessions.get(session_id)
                return list((s.trace if s else [])[-limit:])
            return list(self._global_trace[-limit:])


sessions = SessionStore()
