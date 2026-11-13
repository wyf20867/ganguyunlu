"""验证 RAG 与 Agent 两条模型链路分别降级且互不牵连。

前置：除主后端（8000）外，再起两个带环境变量覆盖的实例：

    # 实例 A（8001）：模拟 qwen-plus key 缺失，RAG 仍指向本地 Ollama
    $env:DASHSCOPE_API_KEY=''; $env:AGENT_LLM_API_KEY=''
    ..\\..\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --port 8001

    # 实例 B（8002）：模拟 Ollama 不可达，Agent 主链路仍指向 qwen-plus
    $env:RAG_LLM_BASE_URL='http://127.0.0.1:9'; $env:AGENT_FALLBACK_BASE_URL='http://127.0.0.1:9'
    ..\\..\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --port 8002

用法：
    .venv\\Scripts\\python.exe scripts\\quality\\dual_chain_degrade_check.py
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import httpx

# scripts/quality/dual_chain_degrade_check.py -> ROOT = 项目根目录
ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "eval" / "agent"


def login(client: httpx.Client, username: str = "tech01", password: str = "demo1234") -> str:
    body = client.post("/api/v1/auth/login", json={"username": username, "password": password}).json()
    if body.get("code") != 0:
        raise RuntimeError(f"登录失败：{body}")
    return body["data"]["token"]


def check(base: str, label: str) -> dict:
    with httpx.Client(base_url=base, timeout=180.0) as client:
        token = login(client)
        headers = {"Authorization": f"Bearer {token}"}
        rag_health = client.get("/api/v1/knowledge/model-health", params={"deep": True}, headers=headers).json()["data"]
        agent_health = client.get("/api/v1/agent/model-health", params={"deep": False}, headers=headers).json()["data"]
        rag = client.post(
            "/api/v1/knowledge/ask",
            json={"question": "沥青路面坑槽修补有哪些要求？", "top_k": 5},
            headers=headers,
        ).json()["data"]
        run = client.post(
            "/api/v1/agent/run",
            json={"query": "X103 的路况怎么样？", "max_steps": 3},
            headers=headers,
            timeout=180,
        ).json()["data"]
    result = {
        "label": label,
        "base_url": base,
        "rag_health": {
            "status": rag_health["status"],
            "model": rag_health["model"],
            "provider": rag_health["provider"],
            "message": rag_health["message"],
        },
        "agent_health": {
            "status": agent_health["status"],
            "active": agent_health["active"],
            "primary_status": agent_health["primary"]["status"],
            "fallback_status": agent_health["fallback"]["status"],
        },
        "rag_answer": {
            "mode": rag["mode"],
            "refused": rag["refused"],
            "citations": len(rag["citations"] or []),
            "planner_note": rag["planner_note"],
        },
        "agent_run": {
            "plan_source": run["plan_source"],
            "steps_count": run["steps_count"],
            "error_message": run["error_message"],
            "tools": [step["tool_name"] for step in run["steps"]],
            "duration_ms": run["duration_ms"],
        },
    }
    print(f"\n=== {label}（{base}）===")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--missing-key", default="http://127.0.0.1:8001")
    parser.add_argument("--ollama-down", default="http://127.0.0.1:8002")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_path = OUT_DIR / f"degrade_{stamp}.json"

    missing_key = check(args.missing_key, "A-模拟 qwen-plus key 缺失")
    ollama_down = check(args.ollama_down, "B-模拟 Ollama 不可达")

    checks = [
        (
            "A: Agent 主链路报告 missing_key",
            missing_key["agent_health"]["primary_status"] == "missing_key",
        ),
        ("A: Agent 降级到 Ollama（active=llm:qwen3:1.7b）", missing_key["agent_health"]["active"] == "llm:qwen3:1.7b"),
        (
            "A: 运行记录 plan_source 标明 Ollama",
            missing_key["agent_run"]["plan_source"] == "llm:qwen3:1.7b" and missing_key["agent_run"]["steps_count"] >= 1,
        ),
        (
            "A: 提示“未配置/API Key”且功能未不可用",
            "未配置" in (missing_key["agent_run"]["error_message"] or "")
            or "API Key" in (missing_key["agent_run"]["error_message"] or ""),
        ),
        (
            "A: RAG 链路不受影响（Ollama 正常、带引用）",
            missing_key["rag_health"]["status"] == "ok"
            and missing_key["rag_answer"]["mode"] == "llm"
            and missing_key["rag_answer"]["citations"] > 0,
        ),
        ("B: RAG 链路报告不可达", ollama_down["rag_health"]["status"] in {"unreachable", "model_missing", "error", "timeout"}),
        ("B: RAG 问答降级为抽取式", ollama_down["rag_answer"]["mode"] == "extractive" and ollama_down["rag_answer"]["refused"] is False),
        ("B: Agent 主链路不受影响（qwen-plus）", ollama_down["agent_health"]["active"] == "llm:qwen-plus"),
        ("B: Agent 运行仍由 qwen-plus 完成", ollama_down["agent_run"]["plan_source"] == "llm:qwen-plus"),
    ]
    ok = True
    print("\n=== 降级独立性检查 ===")
    for name, passed in checks:
        print(f"[{'PASS' if passed else 'FAIL'}] {name}")
        ok = ok and passed

    out_path.write_text(
        json.dumps(
            {"generated_at": stamp, "missing_key": missing_key, "ollama_down": ollama_down, "checks": checks},
            ensure_ascii=False,
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )
    print(f"\n降级证据已保存：{out_path}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
