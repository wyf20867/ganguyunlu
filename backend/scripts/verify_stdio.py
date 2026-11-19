"""MCP stdio 传输端到端验证（无需 FastAPI 服务、无需代理）。

覆盖：initialize 握手、通知不挂起、tools/list 角色过滤、tools/call 真实执行、
资源与提示词、连续多帧不串包、子进程可靠回收。

运行（项目根目录）：
    .venv/Scripts/python.exe backend/scripts/verify_stdio.py
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path
from types import SimpleNamespace

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

# 直连环境，避免代理干扰
for key in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
    os.environ.pop(key, None)

from app.mcp.client import MCPClient, StdioTransport  # noqa: E402
from app.mcp.protocol import RpcError  # noqa: E402

PASS = "[PASS]"
FAIL = "[FAIL]"


def check(cond: bool, label: str, detail: str = "") -> bool:
    print(f"{PASS if cond else FAIL} {label}" + (f" — {detail}" if detail else ""))
    return cond


def make_client(role: str) -> MCPClient:
    user = SimpleNamespace(
        id=1, username=f"verify-{role}", real_name="Verify", role=role, status=1
    )
    return MCPClient(StdioTransport(user=user, timeout=15))


def main() -> int:
    results: list[bool] = []

    # ---- 1. admin 完整链路 ----
    print("\n[1] admin 角色：握手 / 工具发现 / 调用 / 资源 / 提示词")
    c = make_client("admin")
    try:
        t0 = time.perf_counter()
        init = c.initialize()
        results.append(check(bool(init) and c.session_id is not None,
                             "initialize 返回会话", c.session_id[:8] if c.session_id else "无"))
        tools = c.list_tools()
        names = [t["name"] for t in tools]
        results.append(check(len(tools) == 10, "tools/list 发现 10 个工具", f"实际 {len(tools)}"))
        results.append(check(all(t.get("annotations", {}).get("readOnlyHint") for t in tools),
                             "工具均标注只读"))

        r = c.call_tool("query_route_health", {"route_code": "X101"})
        text = r.get("content", [{}])[0].get("text", "")
        results.append(check(r.get("isError") is False and "X101" in text,
                             "tools/call 返回真实路况", f"isError={r.get('isError')}"))
        results.append(check(r.get("structuredContent", {}).get("ok") is True,
                             "结构化内容 ok=true"))

        resources = c.list_resources()
        results.append(check(len(resources) >= 8, "resources/list 返回资源", f"实际 {len(resources)}"))
        rt = c.read_resource("gl://pci/indicators")
        results.append(check("contents" in rt and "PCI" in str(rt),
                             "resources/read 读取资源"))

        prompts = c.list_prompts()
        results.append(check(len(prompts) == 4, "prompts/list 返回 4 个提示词", f"实际 {len(prompts)}"))

        c.ping()
        elapsed = int((time.perf_counter() - t0) * 1000)
        results.append(check(True, "通知类消息未挂起", f"全流程 {elapsed}ms"))
        results.append(check(len(c.frames) >= 12, "逐帧报文可追溯", f"{len(c.frames)} 帧"))
    finally:
        c.close()
    results.append(check(c.transport.proc is None, "close() 回收子进程"))

    # ---- 2. viewer 角色过滤 ----
    print("\n[2] viewer 角色：工具按角色过滤")
    c2 = make_client("viewer")
    try:
        c2.initialize()
        tools2 = [t["name"] for t in c2.list_tools()]
        results.append(check("calculate_metrics" not in tools2 and "query_inspections" not in tools2,
                             "viewer 看不到受限工具", f"可见 {len(tools2)} 个"))
        try:
            c2.call_tool("calculate_metrics", {})
            denied = False
        except RpcError as exc:
            denied = "无权" in exc.message
        results.append(check(denied,
                             "viewer 调用受限工具被协议层拒绝", "抛出 RpcError(-32602)"))
    finally:
        c2.close()

    # ---- 3. 连续多帧不串包 ----
    print("\n[3] 连续多帧调用一致性")
    c3 = make_client("admin")
    try:
        c3.initialize()
        ok_all = True
        for code in ("X101", "X102"):
            r = c3.call_tool("query_route_health", {"route_code": code})
            txt = r.get("content", [{}])[0].get("text", "")
            ok_all = ok_all and (r.get("isError") is False and code in txt)
        results.append(check(ok_all, "连续调用按序返回、无串包"))
    finally:
        c3.close()

    passed = sum(results)
    total = len(results)
    print(f"\n结果：{passed}/{total} 通过")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
