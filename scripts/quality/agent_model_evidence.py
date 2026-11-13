"""A-02 实测证据：Agent 走 qwen-plus（DashScope），RAG 走本地 Ollama，两条链路独立自检与降级。

用法：
    .venv\\Scripts\\python.exe scripts\\quality\\agent_model_evidence.py
    .venv\\Scripts\\python.exe scripts\\quality\\agent_model_evidence.py --base http://127.0.0.1:8000

前置：后端已启动；AGENT_LLM_* 指向 DashScope qwen-plus（key 已配置或 DASHSCOPE_API_KEY 环境变量），
RAG_LLM_* 指向本地 Ollama qwen3:1.7b。脚本会真实调用 /api/v1/agent/run 与 /api/v1/knowledge/ask
（不 mock），并把每次运行的完整记录（plan_source、模型名、每步工具名/参数/耗时/结果、
最终回答、引用）写入 eval/agent/run_YYYYmmdd_HHMMSS.json。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime
from pathlib import Path

import httpx

# scripts/quality/agent_model_evidence.py -> ROOT = 项目根目录
ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "eval" / "agent"


def login(client: httpx.Client, username: str, password: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    resp.raise_for_status()
    body = resp.json()
    if body.get("code") != 0:
        raise RuntimeError(f"登录失败 {username}: {body}")
    return body["data"]["token"]


def run_agent(
    client: httpx.Client,
    token: str,
    label: str,
    query: str,
    max_steps: int = 5,
    force_local: bool = False,
) -> dict:
    print(f"\n=== {label} ===")
    print(f"任务：{query}（force_local={force_local}）")
    resp = client.post(
        "/api/v1/agent/run",
        json={"query": query, "max_steps": max_steps, "force_local": force_local},
        headers={"Authorization": f"Bearer {token}"},
        timeout=180,
    )
    resp.raise_for_status()
    data = resp.json()["data"]
    steps = []
    for step in data.get("steps") or []:
        steps.append(
            {
                "step_index": step["step_index"],
                "tool_name": step["tool_name"],
                "tool_input": step["tool_input"],
                "status": step["status"],
                "latency_ms": step["latency_ms"],
                "error_message": step["error_message"],
                "tool_output_preview": json.dumps(step.get("tool_output"), ensure_ascii=False, default=str)[:600],
            }
        )
        print(
            f"  [{step['step_index']}] {step['tool_name']} {json.dumps(step['tool_input'], ensure_ascii=False)}"
            f" status={step['status']} latency={step['latency_ms']}ms"
            + (f" error={step['error_message']}" if step["error_message"] else "")
        )
    print(
        f"  plan_source={data.get('plan_source')} model={data.get('llm_model')} "
        f"status={data.get('status')} steps={data.get('steps_count')} duration={data.get('duration_ms')}ms"
    )
    if data.get("error_message"):
        print(f"  error_message={data['error_message']}")
    return {
        "label": label,
        "query": query,
        "force_local": force_local,
        "run_no": data.get("run_no"),
        "plan_source": data.get("plan_source"),
        "planner": data.get("planner"),
        "llm_model": data.get("llm_model"),
        "llm_provider": data.get("llm_provider"),
        "plan_meta": data.get("plan_meta"),
        "status": data.get("status"),
        "steps_count": data.get("steps_count"),
        "duration_ms": data.get("duration_ms"),
        "error_message": data.get("error_message"),
        "answer": data.get("answer"),
        "citations": data.get("citations") or [],
        "steps": steps,
    }


def ask_rag(client: httpx.Client, token: str, label: str, question: str) -> dict:
    print(f"\n=== {label} ===")
    print(f"问题：{question}")
    resp = client.post(
        "/api/v1/knowledge/ask",
        json={"question": question, "top_k": 5},
        headers={"Authorization": f"Bearer {token}"},
        timeout=180,
    )
    resp.raise_for_status()
    data = resp.json()["data"]
    print(
        f"  mode={data.get('mode')} refused={data.get('refused')} citations={len(data.get('citations') or [])} "
        f"llm_enabled={data.get('llm_enabled')} llm_model={data.get('llm_model')}"
    )
    print(f"  planner_note={data.get('planner_note')}")
    return {
        "label": label,
        "question": question,
        "mode": data.get("mode"),
        "refused": data.get("refused"),
        "citations": data.get("citations") or [],
        "llm_enabled": data.get("llm_enabled"),
        "llm_model": data.get("llm_model"),
        "llm_provider": data.get("llm_provider"),
        "planner_note": data.get("planner_note"),
        "answer": data.get("answer"),
    }


def check_health(client: httpx.Client, token: str, path: str, deep: bool) -> dict:
    resp = client.get(path, params={"deep": deep}, headers={"Authorization": f"Bearer {token}"}, timeout=120)
    resp.raise_for_status()
    return resp.json()["data"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument(
        "--skip-agent",
        action="store_true",
        help="跳过 Agent 运行（仅自检与 RAG），用于 qwen-plus key 缺失时的降级证据",
    )
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = OUT_DIR / f"run_{stamp}.json"

    with httpx.Client(base_url=args.base.rstrip("/"), timeout=180.0) as client:
        tech = login(client, "tech01", "demo1234")
        viewer = login(client, "viewer01", "demo1234")

        rag_health = check_health(client, tech, "/api/v1/knowledge/model-health", True)
        agent_health = check_health(client, tech, "/api/v1/agent/model-health", True)
        print("\n=== 自检：RAG 链路 ===")
        print(json.dumps(rag_health, ensure_ascii=False, indent=2))
        print("\n=== 自检：Agent 链路（主 + 兜底 + active）===")
        print(json.dumps(agent_health, ensure_ascii=False, indent=2))

        runs: list[dict] = []
        rag_results: list[dict] = []
        if not args.skip_agent:
            runs = [
                run_agent(client, tech, "1-单工具-路况", "X103 的路况怎么样？", 3),
                run_agent(client, tech, "2-单工具-规范检索", "沥青路面坑槽修补有哪些规范要求？", 3),
                run_agent(client, tech, "3-多步依赖-路况到处置依据", "X103 的路况怎么样？请给出病害处置依据", 5),
                run_agent(client, viewer, "4-viewer-权限拦截", "查一下最近的巡查记录", 3),
                run_agent(
                    client,
                    tech,
                    "5-工具失败-不存在的路段单元",
                    "请查询路段单元 X103-K99+000-K99+500-PV-999 的详细情况",
                    3,
                ),
                run_agent(
                    client,
                    tech,
                    "6-同任务-规则规划器对比",
                    "X103 的路况怎么样？请给出病害处置依据",
                    5,
                    force_local=True,
                ),
            ]
        rag_results = [
            ask_rag(client, tech, "R1-RAG带引用回答", "沥青路面坑槽修补有哪些要求？"),
            ask_rag(client, tech, "R2-RAG资料外拒答", "如何办理不动产登记抵押手续？"),
        ]

    payload = {
        "generated_at": stamp,
        "base_url": args.base,
        "env": {"DASHSCOPE_API_KEY_set": bool(os.getenv("DASHSCOPE_API_KEY")), "DASHSCOPE_API_KEY_tail4": (os.getenv("DASHSCOPE_API_KEY") or "")[-4:] or None},
        "rag_health": rag_health,
        "agent_health": agent_health,
        "summary": [
            {
                "label": item["label"],
                "plan_source": item["plan_source"],
                "status": item["status"],
                "steps_count": item["steps_count"],
                "duration_ms": item["duration_ms"],
                "tools": [step["tool_name"] for step in item["steps"]],
                "model_calls": (item.get("plan_meta") or {}).get("model_calls"),
            }
            for item in runs
        ],
        "rag_summary": [
            {"label": item["label"], "mode": item["mode"], "refused": item["refused"], "citations": len(item["citations"])}
            for item in rag_results
        ],
        "runs": runs,
        "rag_runs": rag_results,
    }
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    print("\n=== 汇总：Agent ===")
    for row in payload["summary"]:
        print(
            f"{row['label']}: plan_source={row['plan_source']} status={row['status']} "
            f"steps={row['steps_count']} tools={row['tools']} model_calls={row['model_calls']}"
        )
    print("\n=== 汇总：RAG ===")
    for row in payload["rag_summary"]:
        print(f"{row['label']}: mode={row['mode']} refused={row['refused']} citations={row['citations']}")
    print(f"\n运行记录已保存：{out_path}")

    llm_runs = [item for item in runs if (item["plan_source"] or "").startswith("llm:")]
    # 主模型可能来自模型服务管理的默认服务商，从自检结果取实际模型名而非写死 qwen-plus
    primary_model = (agent_health.get("primary") or {}).get("model") or "qwen-plus"
    primary_source = f"llm:{primary_model}"
    qwen_runs = [item for item in runs if item["plan_source"] == primary_source]
    multi = next((item for item in runs if item["label"].startswith("3-")), None)
    denied = next((item for item in runs if item["label"].startswith("4-")), None)
    failed = next((item for item in runs if item["label"].startswith("5-")), None)
    rag_supported = next((item for item in rag_results if item["label"].startswith("R1-")), None)
    rag_refused = next((item for item in rag_results if item["label"].startswith("R2-")), None)
    checks = [
        (f"Agent 链路 active 为主模型（{primary_model}）", agent_health.get("active") == primary_source),
        (f"至少 3 条任务由主模型完成（{primary_source}）", len(qwen_runs) >= 3),
        ("多步依赖任务由主模型完成", bool(multi and multi["plan_source"] == primary_source and multi["steps_count"] >= 2)),
        ("viewer 权限被工具层拦截", bool(denied and any(step["status"] == 2 for step in denied["steps"]))),
        ("工具失败场景有记录", bool(failed and any(step["status"] != 0 for step in failed["steps"]))),
        ("RAG 链路（Ollama）可用", rag_health.get("status") == "ok"),
        ("RAG 带引用回答", bool(rag_supported and rag_supported["mode"] == "llm" and len(rag_supported["citations"]) > 0)),
        ("RAG 资料外拒答", bool(rag_refused and rag_refused["refused"] is True and len(rag_refused["citations"]) == 0)),
    ]
    ok = True
    print("\n=== 证据检查 ===")
    for name, passed in checks:
        print(f"[{'PASS' if passed else 'FAIL'}] {name}")
        ok = ok and passed
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
