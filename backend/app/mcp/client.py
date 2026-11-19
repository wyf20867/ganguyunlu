"""MCP Client：完整握手 + 工具发现 + 工具调用，支持三种传输。

- HttpTransport：走标准 Streamable HTTP（POST JSON-RPC、Mcp-Session-Id、Bearer 鉴权）
- InProcessTransport：同一进程内走完整协议报文，供管理接口与 Agent 主链路低延迟复用
- StdioTransport：真实拉起 `backend/scripts/mcp_stdio_server.py` 独立子进程，
  按 NDJSON 逐帧通信；带读超时、stderr 排空与可靠回收，不挂起、不阻塞读管道

无论哪种传输，客户端都严格执行 initialize → notifications/initialized →
tools/list → tools/call，不做「跳过握手直接调函数」的假 MCP。
"""
from __future__ import annotations

import itertools
import json
import os
import queue
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from app.mcp import protocol as P
from app.mcp.server import MCPContext, server

CLIENT_INFO = {"name": "ganguyunlu-mcp-client", "version": "1.0.0"}
CLIENT_CAPABILITIES = {"tools": {}, "resources": {}, "prompts": {}, "sampling": {}}

STDIO_DEFAULT_SCRIPT = "scripts/mcp_stdio_server.py"
STDIO_READ_TIMEOUT = 30  # 单帧响应等待上限（秒），避免子进程异常时永久挂起


class Transport:
    """传输接口：send(消息, session_id) → (响应或 None, 新的 session_id)。"""

    name = "base"

    def send(self, message: dict, session_id: str | None) -> tuple[dict | None, str | None]:
        raise NotImplementedError

    def close(self) -> None:
        pass


class InProcessTransport(Transport):
    name = "inprocess"

    def __init__(self, user: Any = None):
        self.user = user

    def send(self, message: dict, session_id: str | None) -> tuple[dict | None, str | None]:
        ctx = MCPContext(
            transport=self.name,
            session=P.sessions.get(session_id),
            user=self.user,
        )
        response = server.dispatch(message, ctx)
        sid = ctx.session.id if ctx.session else session_id
        return response, sid


class HttpTransport(Transport):
    name = "streamable-http"

    def __init__(self, endpoint: str, token: str = "", timeout: int = 30):
        self.endpoint = endpoint
        self.token = token
        self.timeout = timeout

    def send(self, message: dict, session_id: str | None) -> tuple[dict | None, str | None]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if session_id:
            headers["Mcp-Session-Id"] = session_id
        req = urllib.request.Request(
            self.endpoint,
            data=json.dumps(message, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                sid = resp.headers.get("Mcp-Session-Id") or session_id
                if resp.status == 202 or "id" not in message:
                    return None, sid
                body = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")
            try:
                return json.loads(body), session_id
            except json.JSONDecodeError:
                return P.error_result(message.get("id"), P.INTERNAL_ERROR, f"HTTP {exc.code}: {body[:200]}"), session_id

        payload = _parse_body(body)
        if isinstance(payload, dict) and "result" in payload:
            result = payload.get("result") or {}
            sid = (result.get("_meta") or {}).get("sessionId") or sid
        return payload, sid


class StdioTransport(Transport):
    """真实 stdio 子进程传输：拉起独立 Server 进程，按 NDJSON 逐帧通信。

    - 每次构造拉起一个子进程，stdin 写请求、stdout 读响应，UTF-8 行缓冲
    - 身份通过 MCP_ACTOR_* 环境变量注入子进程，与 HTTP 的 JWT 上下文等价
    - 读操作带超时（queue + daemon reader），子进程崩溃或卡死不会让调用方永久挂起
    - stderr 由独立 daemon 线程持续排空，避免管道写满导致子进程阻塞
    - 通知类消息（无 id）写完即返回，不等待响应，与协议层行为一致
    - close() 关闭 stdin 后 terminate，超时再 kill，可靠回收进程
    """

    name = "stdio"

    def __init__(self, script: str | None = None, python: str | None = None,
                 user: Any = None, timeout: int = STDIO_READ_TIMEOUT,
                 env: dict | None = None):
        root = Path(__file__).resolve().parents[2]
        self.script = script or str(root / STDIO_DEFAULT_SCRIPT)
        self.python = python or sys.executable
        self.user = user
        self.timeout = max(1, int(timeout))
        self.extra_env = env or {}
        self.proc: subprocess.Popen | None = None
        self._queue: queue.Queue[str] = queue.Queue()
        self._stderr: list[str] = []
        self._reader: threading.Thread | None = None
        self._drainer: threading.Thread | None = None

    def _build_env(self) -> dict:
        """子进程环境：backend 入 PYTHONPATH，注入调用者身份，强制无缓冲。"""
        env = os.environ.copy()
        backend = str(Path(self.script).resolve().parents[1])
        env["PYTHONPATH"] = backend + os.pathsep + env.get("PYTHONPATH", "")
        env["PYTHONUNBUFFERED"] = "1"
        user = self.user
        if user is not None:
            env["MCP_ACTOR_ID"] = str(getattr(user, "id", 1) or 1)
            env["MCP_ACTOR_ROLE"] = str(getattr(user, "role", "admin") or "admin")
            env["MCP_ACTOR_USERNAME"] = str(getattr(user, "username", "stdio") or "stdio")
            env["MCP_ACTOR_REAL_NAME"] = str(getattr(user, "real_name", "stdio-client") or "stdio-client")
        env.update({k: str(v) for k, v in self.extra_env.items()})
        return env

    def _ensure_started(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            return
        if not Path(self.script).exists():
            raise RuntimeError(f"stdio 服务脚本不存在：{self.script}")
        project_root = str(Path(self.script).resolve().parents[2])
        try:
            self.proc = subprocess.Popen(
                [self.python, self.script],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                cwd=project_root,  # 与主应用同 cwd，保证相对 DATABASE_URL 解析一致
                env=self._build_env(),
            )
        except Exception as exc:  # noqa: BLE001 —— 启动失败转成明确错误，不挂起
            raise RuntimeError(f"stdio 子进程启动失败：{type(exc).__name__}: {exc}") from exc
        self._reader = threading.Thread(target=self._read_loop, daemon=True, name="mcp-stdio-reader")
        self._reader.start()
        self._drainer = threading.Thread(target=self._drain_stderr, daemon=True, name="mcp-stdio-stderr")
        self._drainer.start()

    def _read_loop(self) -> None:
        """守护线程持续读 stdout 入队；结束时放空串唤醒等待中的 send。"""
        assert self.proc is not None and self.proc.stdout is not None
        try:
            for line in self.proc.stdout:
                self._queue.put(line)
        except (ValueError, OSError):
            pass  # 进程关闭时 stdout 被回收，属正常收尾
        finally:
            self._queue.put("")

    def _drain_stderr(self) -> None:
        """守护线程排空 stderr，避免管道写满导致子进程阻塞；保留最近 50 行供排错。"""
        assert self.proc is not None and self.proc.stderr is not None
        try:
            for line in self.proc.stderr:
                self._stderr.append(line.rstrip())
                if len(self._stderr) > 50:
                    del self._stderr[:-50]
        except (ValueError, OSError):
            pass

    def _stderr_hint(self) -> str:
        tail = " | ".join(self._stderr[-3:])
        return f"；stderr: {tail}" if tail else ""

    def send(self, message: dict, session_id: str | None) -> tuple[dict | None, str | None]:
        self._ensure_started()
        assert self.proc is not None and self.proc.stdin is not None
        if self.proc.poll() is not None:
            raise RuntimeError(f"stdio 子进程已退出（code={self.proc.returncode}）{self._stderr_hint()}")
        try:
            self.proc.stdin.write(json.dumps(message, ensure_ascii=False, default=str) + "\n")
            self.proc.stdin.flush()
        except (BrokenPipeError, OSError) as exc:
            raise RuntimeError(f"stdio 子进程写入失败：{exc}{self._stderr_hint()}") from exc

        if P.is_notification(message):  # 通知无响应，不读 stdout
            return None, session_id

        try:
            line = self._queue.get(timeout=self.timeout)
        except queue.Empty as exc:
            raise RuntimeError(
                f"stdio 子进程 {self.timeout}s 内无响应，可能已崩溃或协议卡死{self._stderr_hint()}"
            ) from exc
        if not line.strip():
            raise RuntimeError(f"stdio 子进程 stdout 关闭且未返回响应{self._stderr_hint()}")
        try:
            response = json.loads(line)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"stdio 返回非法 JSON-RPC：{line[:200]}") from exc

        sid = session_id
        if isinstance(response, dict) and "result" in response:
            result = response.get("result") or {}
            sid = (result.get("_meta") or {}).get("sessionId") or sid
        return response, sid

    def close(self) -> None:
        proc = self.proc
        self.proc = None
        if proc is None:
            return
        if proc.stdin is not None:
            try:
                proc.stdin.close()
            except OSError:
                pass
        if proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3)
            except OSError:
                pass


def _parse_body(body: str) -> Any:
    """兼容 application/json 与 text/event-stream 两种 Streamable HTTP 响应。"""
    text = body.strip()
    if not text:
        return None
    if text.startswith("{"):
        return json.loads(text)
    frames = []
    for line in text.splitlines():
        if line.startswith("data:"):
            raw = line[5:].strip()
            if raw and raw != "[DONE]":
                try:
                    frames.append(json.loads(raw))
                except json.JSONDecodeError:
                    continue
    return frames[-1] if frames else None


class MCPClient:
    """最小但完整的 MCP 客户端，保留每一帧报文供前端展示握手过程。"""

    _ids = itertools.count(1)

    def __init__(self, transport: Transport, protocol_version: str = P.DEFAULT_PROTOCOL_VERSION):
        self.transport = transport
        self.protocol_version = protocol_version
        self.session_id: str | None = None
        self.server_info: dict = {}
        self.capabilities: dict = {}
        self.instructions: str = ""
        self.frames: list[dict] = []

    def _next_id(self) -> int:
        return next(self._ids)

    def request(self, method: str, params: dict | None = None) -> Any:
        message = {"jsonrpc": "2.0", "id": self._next_id(), "method": method, "params": params or {}}
        self.frames.append({"direction": "request", "method": method, "message": message})
        response, sid = self.transport.send(message, self.session_id)
        self.session_id = sid or self.session_id
        if response is not None:
            self.frames.append({"direction": "response", "method": method, "message": response})
            if "error" in response:
                err = response["error"]
                raise P.RpcError(err.get("code", P.INTERNAL_ERROR), err.get("message", "MCP 错误"), err.get("data"))
            return response.get("result")
        return None

    def notify(self, method: str, params: dict | None = None) -> None:
        message = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        self.frames.append({"direction": "notification", "method": method, "message": message})
        _, sid = self.transport.send(message, self.session_id)
        self.session_id = sid or self.session_id

    def initialize(self) -> dict:
        result = self.request("initialize", {
            "protocolVersion": self.protocol_version,
            "capabilities": CLIENT_CAPABILITIES,
            "clientInfo": CLIENT_INFO,
        })
        self.protocol_version = result.get("protocolVersion") or self.protocol_version
        self.capabilities = result.get("capabilities") or {}
        self.server_info = result.get("serverInfo") or {}
        self.instructions = result.get("instructions") or ""
        if not self.session_id:
            self.session_id = ((result.get("_meta") or {}).get("sessionId"))
        self.notify("notifications/initialized")
        return result

    def ping(self) -> Any:
        return self.request("ping")

    def list_tools(self) -> list[dict]:
        return (self.request("tools/list") or {}).get("tools", [])

    def call_tool(self, name: str, arguments: dict | None = None) -> dict:
        return self.request("tools/call", {"name": name, "arguments": arguments or {}}) or {}

    def list_resources(self) -> list[dict]:
        return (self.request("resources/list") or {}).get("resources", [])

    def list_resource_templates(self) -> list[dict]:
        return (self.request("resources/templates/list") or {}).get("resourceTemplates", [])

    def read_resource(self, uri: str) -> dict:
        return self.request("resources/read", {"uri": uri}) or {}

    def list_prompts(self) -> list[dict]:
        return (self.request("prompts/list") or {}).get("prompts", [])

    def get_prompt(self, name: str, arguments: dict) -> dict:
        return self.request("prompts/get", {"name": name, "arguments": arguments}) or {}

    def set_level(self, level: str) -> Any:
        return self.request("logging/setLevel", {"level": level})

    def complete(self, ref: dict, argument: dict) -> dict:
        return self.request("completion/complete", {"ref": ref, "argument": argument}) or {}

    def close(self) -> None:
        self.transport.close()

    def summary(self) -> dict:
        return {
            "transport": self.transport.name,
            "session_id": self.session_id,
            "protocol_version": self.protocol_version,
            "server": self.server_info,
            "capabilities": self.capabilities,
            "frames": self.frames,
        }
