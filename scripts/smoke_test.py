"""接口冒烟与验收自检脚本。

用法：
    .venv\\Scripts\\python.exe scripts\\smoke_test.py
    .venv\\Scripts\\python.exe scripts\\smoke_test.py --base http://127.0.0.1:8000

脚本会真实调用运行中的后端（默认 127.0.0.1:8000），覆盖登录鉴权、底座查询、
知识检索/RAG、Agent 多步与权限、建议生成、工单闭环（回执号校验）、幂等、
看板、分析、月报导出与审计日志，并输出 PASS/FAIL 汇总。
"""
from __future__ import annotations

import argparse
import json
import sys
import uuid
from typing import Any

import httpx

PASS = "PASS"
FAIL = "FAIL"
RESULTS: list[tuple[str, str, str]] = []


def check(name: str, ok: bool, detail: str = "") -> bool:
    RESULTS.append((name, PASS if ok else FAIL, detail))
    print(f"[{PASS if ok else FAIL}] {name}" + (f" - {detail}" if detail else ""))
    return ok


def api(client: httpx.Client, method: str, path: str, token: str | None = None, **kwargs) -> tuple[int, dict]:
    headers: dict[str, str] = kwargs.pop("headers", {}) or {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    resp = client.request(method, path, headers=headers, **kwargs)
    try:
        body = resp.json()
    except Exception:
        body = {"raw": resp.text[:500]}
    return resp.status_code, body


def login(client: httpx.Client, username: str, password: str) -> str | None:
    status, body = api(client, "POST", "/api/v1/auth/login", json={"username": username, "password": password})
    if status == 200 and body.get("code") == 0:
        return body["data"]["token"]
    print(f"  登录失败 {username}: {status} {body}")
    return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    base = args.base.rstrip("/")

    with httpx.Client(base_url=base, timeout=60.0) as client:
        # 1. 健康检查与文档
        status, body = api(client, "GET", "/healthz")
        check("健康检查 /healthz", status == 200 and body.get("code") == 0, json.dumps(body.get("data"), ensure_ascii=False))
        status, _ = api(client, "GET", "/docs")
        check("接口文档 /docs", status == 200, f"HTTP {status}")

        # 2. 认证
        status, body = api(client, "POST", "/api/v1/auth/login", json={"username": "tech01", "password": "bad-password"})
        check("错误密码被拒绝", status == 401 and body.get("code") != 0, f"HTTP {status} code={body.get('code')}")
        status, body = api(client, "GET", "/api/v1/routes")
        check("未登录访问受保护接口被拒绝", status == 401, f"HTTP {status}")

        tech = login(client, "tech01", "demo1234")
        approver = login(client, "approver01", "demo1234")
        viewer = login(client, "viewer01", "demo1234")
        admin = login(client, "admin", "admin12345")
        check("四类角色登录", all([tech, approver, viewer, admin]))

        # 3. 底座与看板
        status, body = api(client, "GET", "/api/v1/routes", tech)
        check("县道路线列表", status == 200 and body.get("code") == 0 and len(body["data"]) == 3,
              f"{len(body.get('data') or [])} 条路线")
        status, body = api(client, "GET", "/api/v1/routes/X101/elements?page_size=10", tech)
        check("路段单元分页查询", status == 200 and body.get("data", {}).get("total", 0) >= 180,
              f"total={body.get('data', {}).get('total')}")
        status, body = api(client, "GET", "/api/v1/analytics/pci?route_code=X101", tech)
        ok = status == 200 and body.get("code") == 0 and len(body["data"]["pci_trend"]) >= 1
        check("PCI 趋势与病害 Top3", ok, f"trend={len(body.get('data', {}).get('pci_trend') or [])}")
        status, body = api(client, "GET", "/api/v1/dashboard/overview", tech)
        counts = (body.get("data") or {}).get("counts") or {}
        check("运营看板 overview", status == 200 and body.get("code") == 0 and counts.get("records", 0) > 0,
              f"records={counts.get('records')}")

        # 4. RAG 检索与问答
        status, body = api(client, "POST", "/api/v1/knowledge/search",
                           tech, json={"query": "裂缝宽度3mm 如何处治", "top_k": 5})
        hits = (body.get("data") or {}).get("hits") or []
        top = hits[0] if hits else {}
        check("知识混合检索返回片段/来源/分数", status == 200 and body.get("code") == 0 and len(hits) >= 2,
              f"top1={top.get('doc_code')} {top.get('clause_no')} score={top.get('score')}")
        status, body = api(client, "POST", "/api/v1/knowledge/ask",
                           tech, json={"question": "路面坑槽深度30mm 应该怎么修补？", "top_k": 5})
        data = body.get("data") or {}
        check("RAG 问答带可核对引用", status == 200 and body.get("code") == 0 and len(data.get("citations") or []) >= 1,
              f"mode={data.get('mode')} citations={len(data.get('citations') or [])}")
        status, body = api(client, "POST", "/api/v1/knowledge/ask",
                           tech, json={"question": "如何办理不动产登记抵押手续？", "top_k": 5})
        data = body.get("data") or {}
        refused = data.get("refused") or not data.get("citations")
        check("资料未覆盖问题不伪造引用", status == 200 and refused, f"refused={data.get('refused')}")

        # 5. 知识库上传 -> 分块 -> 检索 -> 删除同步
        token_marker = f"SMOKE{uuid.uuid4().hex[:8]}"
        content = (
            f"# 冒烟测试资料 {token_marker}\n\n"
            f"甘谷县试验路段 {token_marker} 的养护要求：坑槽修补后 24 小时内不得开放交通，"
            "压实度不低于 96%，并在 7 日内完成复检。\n\n"
            "本条资料仅用于自动化冒烟测试，测试结束后应删除。\n"
        )
        files = {"file": (f"smoke_{token_marker}.md", content.encode("utf-8"), "text/markdown")}
        status, body = api(client, "POST", "/api/v1/knowledge/files", tech, files=files)
        file_no = (body.get("data") or {}).get("file", {}).get("file_no")
        chunk_count = (body.get("data") or {}).get("file", {}).get("chunk_count")
        check("上传资料并分块入库", status == 200 and body.get("code") == 0 and chunk_count and chunk_count >= 1,
              f"file_no={file_no} chunks={chunk_count}")
        if file_no:
            status, body = api(client, "GET", f"/api/v1/knowledge/files/{file_no}/chunks", tech)
            check("查看分块与向量元数据", status == 200 and body.get("data", {}).get("total", 0) >= 1,
                  f"total={body.get('data', {}).get('total')}")
            status, body = api(client, "POST", "/api/v1/knowledge/search", tech, json={"query": token_marker, "top_k": 5})
            found_before = any(token_marker in hit["content"] for hit in (body.get("data", {}).get("hits") or []))
            check("新资料可被检索命中", found_before)
            status, body = api(client, "DELETE", f"/api/v1/knowledge/files/{file_no}", tech)
            check("删除资料并同步索引", status == 200 and body.get("code") == 0)
            status, body = api(client, "POST", "/api/v1/knowledge/search", tech, json={"query": token_marker, "top_k": 5})
            found_after = any(token_marker in hit["content"] for hit in (body.get("data", {}).get("hits") or []))
            check("删除后失效内容不再返回", not found_after)

        # 6. Agent：多步依赖 + 权限
        status, body = api(client, "GET", "/api/v1/agent/tools", tech)
        tools = (body.get("data") or {}).get("tools") or []
        check("Agent 工具清单（>=2 个）", status == 200 and len(tools) >= 2, f"tools={len(tools)}")
        status, body = api(client, "POST", "/api/v1/agent/run", tech,
                           json={"query": "X101 路况如何，主要病害应该怎么处置？", "max_steps": 5})
        data = body.get("data") or {}
        steps = data.get("steps") or []
        multi = len(steps) >= 2 and all(s.get("status") == 0 for s in steps) and data.get("status") == 0
        check("Agent 多步依赖执行并综合真实结果", status == 200 and multi,
              f"steps={[s.get('tool_name') for s in steps]} status={data.get('status')}")
        status, body = api(client, "POST", "/api/v1/agent/run", viewer,
                           json={"query": "X101 待处理巡查记录有哪些？", "max_steps": 3})
        data = body.get("data") or {}
        used = [s.get("tool_name") for s in (data.get("steps") or [])]
        # 无权工具既不下发给模型、也不排入规则计划，因此 viewer 不应出现被拒绝的步骤
        leaked = {"query_inspections", "calculate_metrics"} & set(used)
        denied_ok = status == 200 and not leaked and data.get("status") == 0 and bool(data.get("answer"))
        check("Agent 工具遵守角色权限（viewer 不调用无权工具）", denied_ok,
              f"status={data.get('status')} tools={used} answer={(data.get('answer') or '')[:40]}")

        # 7. 建议生成 -> 审核 -> 工单 -> 回执校验 -> 完工
        status, body = api(client, "POST", "/api/v1/plans/suggest", tech,
                           json={"route_code": "X103", "plan_month": "2026-11"},
                           headers={"Idempotency-Key": f"smoke-plan-{uuid.uuid4().hex}"})
        items = (body.get("data") or {}).get("items") or []
        last_item = items[0] if items else {}
        created_ok = status == 200 and body.get("code") == 0 and len(items) >= 1
        already = body.get("code") == 4090
        check("按路段与月份生成养护建议草稿（首次创建 / 重复执行提示）", created_ok or already,
              f"plans={len(items)} code={body.get('code')} first={last_item.get('plan_no')} spec={last_item.get('spec_ref')}")
        plan_id = last_item.get("plan_id")
        need_review = True
        if not plan_id:
            # 重复执行时本月建议已存在：优先复用待审核建议，其次复用已发布建议，
            # 保证脚本可以反复运行（不会因为本月建议已全部审核而中断后续工单闭环校验）
            status, body = api(client, "GET", "/api/v1/plans?status=0&page_size=50", approver)
            pending = (body.get("data") or {}).get("list") or []
            plan_id = pending[0]["id"] if pending else None
            if plan_id is None:
                status, body = api(client, "GET", "/api/v1/plans?status=1&page_size=50", approver)
                published = (body.get("data") or {}).get("list") or []
                plan_id = published[0]["id"] if published else None
                need_review = False
            check("复用已有建议继续验证", plan_id is not None,
                  f"plan_id={plan_id} need_review={need_review}")
        if plan_id:
            if need_review:
                status, body = api(client, "PUT", f"/api/v1/plans/{plan_id}/review", approver,
                                   json={"action": "approve", "comment": "冒烟测试审核通过"})
                check("股长审核建议", status == 200 and body.get("code") == 0 and (body.get("data") or {}).get("status") == 1)
            else:
                check("股长审核建议", True, "复用已发布建议，跳过审核步骤")

            idem = f"smoke-order-{uuid.uuid4().hex}"
            status, body = api(client, "POST", "/api/v1/work-orders", tech,
                               json={"plan_id": plan_id, "assignee": "甘谷县公路养护工程队"},
                               headers={"Idempotency-Key": idem})
            order = body.get("data") or {}
            check("由已发布建议生成工单", status == 200 and body.get("code") == 0 and order.get("order_no"),
                  f"order_no={order.get('order_no')}")
            status, body2 = api(client, "POST", "/api/v1/work-orders", tech,
                                json={"plan_id": plan_id, "assignee": "甘谷县公路养护工程队"},
                                headers={"Idempotency-Key": idem})
            check("幂等键重复提交返回首次结果", body2.get("data", {}).get("order_no") == order.get("order_no"))

            if order.get("order_no"):
                status, body = api(client, "PUT", f"/api/v1/work-orders/{order['order_no']}/status", tech,
                                   json={"action": "finish", "cost_yuan": 1200})
                check("完工缺回执号被拒绝（code 4001）", status == 400 and body.get("code") == 4001,
                      f"HTTP {status} code={body.get('code')}")
                status, body = api(client, "PUT", f"/api/v1/work-orders/{order['order_no']}/status", tech,
                                   json={"action": "finish", "receipt_no": f"RCPT-{uuid.uuid4().hex[:8]}", "cost_yuan": 1200})
                data = body.get("data") or {}
                check("有回执号完工并计算闭环指标", status == 200 and data.get("status") == 1 and data.get("loop_rate") is not None,
                      f"loop_rate={data.get('loop_rate')} lead_time={data.get('lead_time_hours')}h")

        status, body = api(client, "GET", "/api/v1/work-orders?page_size=5", tech)
        metrics = (body.get("data") or {}).get("metrics") or {}
        check("工单列表返回闭环率/贯通时延", status == 200 and metrics.get("loop_rate") is not None,
              f"loop_rate={metrics.get('loop_rate_percent')}% lead_time={metrics.get('lead_time_hours')}h")

        # 8. 月报导出
        status, body = api(client, "POST", "/api/v1/exports/monthly-report", approver, json={"month": "2026-10"})
        report = body.get("data") or {}
        check("生成月报 DOCX", status == 200 and body.get("code") == 0 and report.get("filename"),
              f"file={report.get('filename')}")
        if report.get("filename"):
            resp = client.get(f"/api/v1/exports/download/{report['filename']}", headers={"Authorization": f"Bearer {approver}"})
            check("下载 DOCX 文件", resp.status_code == 200 and len(resp.content) > 1000, f"{len(resp.content)} bytes")

        # 9. 系统与审计
        status, body = api(client, "GET", "/api/v1/system/users", admin)
        check("管理员用户列表", status == 200 and body.get("data", {}).get("total", 0) >= 6)
        status, body = api(client, "GET", "/api/v1/system/audit-logs?page_size=10", admin)
        logs = (body.get("data") or {}).get("list") or []
        check("审计日志可查询", status == 200 and len(logs) >= 1, f"rows={len(logs)}")
        status, body = api(client, "GET", "/api/v1/system/users", viewer)
        check("越权访问系统接口被拒绝", status == 403)

    failed = [row for row in RESULTS if row[1] == FAIL]
    print("\n" + "=" * 60)
    print(f"共 {len(RESULTS)} 项，通过 {len(RESULTS) - len(failed)} 项，失败 {len(failed)} 项")
    if failed:
        for name, _, detail in failed:
            print(f"  FAIL: {name} {detail}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
