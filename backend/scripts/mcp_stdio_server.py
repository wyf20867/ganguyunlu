"""MCP stdio 独立服务进程：按 MCP 标准的 stdio 传输暴露甘谷云路工具。

设计要点：
- stdin 逐行读取 NDJSON（一行一条 JSON-RPC 2.0 消息），stdout 只写 JSON-RPC 响应，
  两者均强制 UTF-8；**任何日志只能写 stderr**，否则会污染协议通道导致客户端解析失败
- 协议处理不另写实现，直接复用 `app.mcp.server.server.dispatch()`，与 HTTP / inprocess
  共用同一套工具、角色权限与参数校验，不存在口径漂移
- 会话：进程内 `P.sessions` 维护，initialize 后从响应 `_meta.sessionId` 记住会话，
  后续请求带回；通知类消息（无 id）dispatch 返回 None，不向 stdout 写任何内容
- 身份：stdio 无 JWT 上下文，角色通过环境变量注入（供 tools/list 过滤与 tools/call 校验）：
  MCP_ACTOR_ID / MCP_ACTOR_ROLE / MCP_ACTOR_USERNAME / MCP_ACTOR_REAL_NAME
  未设置时兜底为 admin(id=1)，与 server._actor_id 的无鉴权兜底口径一致

典型用法（客户端 mcp.json）：
  {"mcpServers": {"ganguyunlu": {"command": "python",
    "args": ["backend/scripts/mcp_stdio_server.py"],
    "env": {"MCP_ACTOR_ROLE": "admin"}}}}
"""
from __future__ import annotations

import json
import os
import sys
from types import SimpleNamespace

# 以 `python backend/scripts/mcp_stdio_server.py` 直接启动时，保证 backend 在 sys.path
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from app.mcp import protocol as P  # noqa: E402
from app.mcp.server import MCPContext, server  # noqa: E402


def _log(msg: str) -> None:
    """日志只走 stderr，绝不污染 stdout 协议通道。"""
    print(f"[mcp-stdio] {msg}", file=sys.stderr, flush=True)


def _actor_from_env() -> SimpleNamespace:
    """从环境变量构造调用身份；缺省 admin(id=1) 与 server 无鉴权兜底保持一致。"""
    def _as_int(name: str, default: int) -> int:
        try:
            return int(os.environ.get(name, default))
        except (TypeError, ValueError):
            return default

    return SimpleNamespace(
        id=_as_int("MCP_ACTOR_ID", 1),
        username=os.environ.get("MCP_ACTOR_USERNAME", "stdio"),
        real_name=os.environ.get("MCP_ACTOR_REAL_NAME", "stdio-client"),
        role=os.environ.get("MCP_ACTOR_ROLE", "admin") or "admin",
        status=1,
    )


def main() -> None:
    # Windows 下 stdin/stdout 默认可能是 GBK，强制 UTF-8 避免中文参数/返回乱码
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(encoding="utf-8", errors="replace")

    # 默认 DATABASE_URL=sqlite:///./data/gangu_road.db 是相对 cwd 的路径。
    # 外部 MCP 客户端可能从任意目录拉起本脚本，故切到项目根，保证相对路径与主应用一致。
    # 若调用方显式设置了绝对 DATABASE_URL，则 chdir 不影响其解析。
    project_root = os.path.dirname(BACKEND_DIR)
    try:
        os.chdir(project_root)
    except OSError as exc:
        _log(f"警告：无法切换工作目录到 {project_root}：{exc}")

    actor = _actor_from_env()
    session_id: str | None = None
    _log(f"stdio 服务就绪 actor={actor.username}/{actor.role} id={actor.id} cwd={os.getcwd()}")

    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            _stdout_write(P.error_result(None, P.PARSE_ERROR, "请求体不是合法 JSON"))
            continue

        ctx = MCPContext(transport="stdio", session=P.sessions.get(session_id), user=actor)
        try:
            response = server.dispatch(message, ctx)
        except Exception as exc:  # noqa: BLE001 —— 最外层兜底，进程不因单条坏消息退出
            msg_id = message.get("id") if isinstance(message, dict) else None
            response = P.error_result(msg_id, P.INTERNAL_ERROR, f"stdio 内部错误：{type(exc).__name__}: {exc}")

        if response is None:  # 通知类：不回复
            continue

        result = response.get("result") if isinstance(response, dict) else None
        if isinstance(result, dict):
            sid = (result.get("_meta") or {}).get("sessionId")
            if sid:
                session_id = sid
        _stdout_write(response)

    _log("stdin 关闭，stdio 服务退出")


def _stdout_write(payload: dict) -> None:
    """写一条 JSON-RPC 响应并立即 flush，保证客户端无需等待缓冲即可读到。"""
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, default=str) + "\n")
    sys.stdout.flush()


if __name__ == "__main__":
    main()
