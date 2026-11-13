r"""核心接口自动化测试（pytest + FastAPI TestClient）。

运行（项目根目录）：
    uv run pytest

前置条件：已执行 `uv run python scripts/init_db.py` 与 `uv run python scripts/seed_demo.py`，
数据落在 SQLite 单文件 data/gangu_road.db；无需启动任何数据库服务。
测试以只读校验为主；唯一写操作为“空回执完工”，服务端应在落库前以 4001 拒绝，不会改变数据。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.main import app  # noqa: E402

API = "/api/v1"


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


def login(client: TestClient, username: str, password: str = "demo1234") -> dict:
    resp = client.post(f"{API}/auth/login", json={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["code"] == 0, body
    return {"Authorization": f"Bearer {body['data']['token']}"}


@pytest.fixture(scope="session")
def tech_headers(client):
    return login(client, "tech01")


@pytest.fixture(scope="session")
def approver_headers(client):
    return login(client, "approver01")


@pytest.fixture(scope="session")
def admin_headers(client):
    return login(client, "admin", "admin12345")


@pytest.fixture(scope="session")
def viewer_headers(client):
    return login(client, "viewer01")


# ---------------- 基础设施 ----------------
def test_health(client):
    body = client.get("/healthz").json()
    assert body["code"] == 0
    assert body["data"]["database"] == "up"


def test_openapi_docs(client):
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json").json()
    assert any(path.startswith(f"{API}/knowledge") for path in schema["paths"])


def test_bad_password(client):
    resp = client.post(f"{API}/auth/login", json={"username": "tech01", "password": "wrongpass"})
    assert resp.status_code == 401
    assert resp.json()["code"] == 4010


def test_protected_requires_token(client):
    assert client.get(f"{API}/inspections").status_code == 401


# ---------------- 业务底座 ----------------
def test_routes_and_elements(client, tech_headers):
    routes = client.get(f"{API}/routes", headers=tech_headers).json()["data"]
    assert len(routes) >= 3
    code = routes[0]["route_code"]
    data = client.get(f"{API}/routes/{code}/elements", params={"page_size": 100}, headers=tech_headers).json()["data"]
    assert data["page_size"] <= 100
    assert data["total"] > 0


def test_inspection_create_read_delete(client, tech_headers):
    payload = {
        "route_code": "X101",
        "raw_text": "X101线K12+350处路面出现横向裂缝，缝宽约3毫米，属中等病害，需灌缝处理。",
        "stk_raw": "K12+350",
        "inspector": "自动化测试",
    }
    created = client.post(f"{API}/inspections", json=payload, headers=tech_headers).json()
    assert created["code"] == 0, created
    record_id = created["data"]["record_id"]
    detail = client.get(f"{API}/inspections/{record_id}", headers=tech_headers).json()["data"]
    assert detail["record"]["record_id"] == record_id
    deleted = client.delete(f"{API}/inspections/{record_id}", headers=tech_headers).json()
    assert deleted["data"]["deleted"] is True
    assert client.get(f"{API}/inspections/{record_id}", headers=tech_headers).status_code == 404


def test_dashboard_and_analytics(client, tech_headers):
    overview = client.get(f"{API}/dashboard/overview", headers=tech_headers).json()["data"]
    assert overview["counts"]["records"] > 0
    pci = client.get(f"{API}/analytics/pci", headers=tech_headers).json()["data"]
    assert pci["pci_trend"]


# ---------------- RAG ----------------
def test_knowledge_stats_and_clauses(client, tech_headers):
    stats = client.get(f"{API}/knowledge/stats", headers=tech_headers).json()["data"]
    assert stats["chunks"]["total"] > 0
    assert stats["embedding"]
    clauses = client.get(f"{API}/knowledge/clauses", headers=tech_headers).json()["data"]
    assert len(clauses) >= 5


def test_hybrid_search_returns_scores(client, tech_headers):
    body = client.post(
        f"{API}/knowledge/search",
        json={"query": "沥青路面坑槽修补要求", "top_k": 5},
        headers=tech_headers,
    ).json()
    assert body["code"] == 0
    hits = body["data"]["hits"]
    assert hits, "检索无结果"
    assert {"chunk_no", "content", "score", "bm25_score", "vector_score"} <= set(hits[0])


def test_rag_answer_with_citations(client, tech_headers):
    data = client.post(
        f"{API}/knowledge/ask",
        json={"question": "沥青路面坑槽修补有哪些要求？", "top_k": 5},
        headers=tech_headers,
    ).json()["data"]
    assert data["refused"] is False
    assert data["citations"], "有依据的问题应返回引用"
    assert data["citations"][0]["content"], "引用应带全文，供前端展开核对"
    assert len(data["citations"][0]["content"]) >= len(data["citations"][0]["quote"])


def test_rag_refuses_out_of_scope(client, tech_headers):
    data = client.post(
        f"{API}/knowledge/ask",
        json={"question": "如何办理不动产登记抵押手续？", "top_k": 5},
        headers=tech_headers,
    ).json()["data"]
    assert data["refused"] is True
    assert data["citations"] == []


def test_rag_falls_back_to_extractive_without_model(client, tech_headers, monkeypatch):
    from app.services import knowledge as knowledge_service

    monkeypatch.setattr(knowledge_service.llm, "available", lambda cfg: True)
    monkeypatch.setattr(knowledge_service.llm, "chat", lambda *args, **kwargs: None)
    data = client.post(
        f"{API}/knowledge/ask",
        json={"question": "沥青路面坑槽修补有哪些要求？", "top_k": 5},
        headers=tech_headers,
    ).json()["data"]
    assert data["mode"] == "extractive"
    assert data["refused"] is False
    assert data["citations"], "降级后仍应返回检索片段与引用"


def test_rag_model_health_reports_status(client, tech_headers):
    data = client.get(f"{API}/knowledge/model-health", params={"deep": False}, headers=tech_headers).json()["data"]
    assert data["label"] == "rag"
    assert data["configured"] in (True, False)
    assert data["status"] in {
        "ok",
        "disabled",
        "missing_key",
        "unreachable",
        "model_missing",
        "timeout",
        "error",
        "empty_reply",
    }
    assert data["model"]
    assert data["message"]


def test_rag_chain_ignores_agent_key(client, tech_headers, monkeypatch):
    """RAG 自检只看 RAG_LLM_*：Agent 的 key 缺失不应影响 RAG 链路状态。"""
    from app.api import knowledge_api as knowledge_api_module

    monkeypatch.setattr(knowledge_api_module.settings, "agent_llm_api_key", "")
    data = client.get(f"{API}/knowledge/model-health", params={"deep": False}, headers=tech_headers).json()["data"]
    assert data["label"] == "rag"
    assert data["status"] in {"ok", "unreachable", "model_missing", "timeout", "error", "empty_reply", "disabled"}


# ---------------- Agent ----------------
def test_agent_tools_catalog(client, viewer_headers):
    data = client.get(f"{API}/agent/tools", headers=viewer_headers).json()["data"]
    assert len(data["tools"]) >= 2
    names = {tool["name"] for tool in data["tools"]}
    assert {"search_knowledge", "query_route_health", "calculate_metrics"} <= names
    assert data["max_steps"] <= 5
    # 模型可能来自「模型服务管理」默认服务商，也可能来自 .env 主链路：
    # 断言与实际解析结果一致，不写死模型名（否则用户改默认服务商就会挂）。
    assert data["llm_model"]
    assert data["llm_source"] in {"database", "env"}
    assert data["llm_provider"] == "openai_compatible"
    assert data["fallback_llm"]["enabled"] is True
    assert data["fallback_llm"]["provider"] == "ollama"


def test_agent_multi_step_dependency(client, tech_headers):
    data = client.post(
        f"{API}/agent/run",
        json={"query": "X103 的路况怎么样？请给出病害处置依据", "max_steps": 5, "force_local": True},
        headers=tech_headers,
    ).json()["data"]
    assert data["run_no"].startswith("AR")
    assert data["steps_count"] >= 2
    tools = [step["tool_name"] for step in data["steps"]]
    assert "query_route_health" in tools and "search_knowledge" in tools
    assert data["status"] == 0
    assert data["citations"], "规范检索步骤应产生引用"


def test_agent_role_permission_enforced(client, viewer_headers):
    """A-04 / C-04：viewer 的计划里不应出现无权工具；即便绕过规划，底层执行仍拒绝。"""
    from app.core.errors import BizError
    from app.services.agent import _local_plan, execute_tool

    plan_tools = [step["tool"] for step in _local_plan("查一下最近的巡查记录", "viewer")]
    assert "query_inspections" not in plan_tools, "无权工具不应排入 viewer 的执行计划"

    data = client.post(
        f"{API}/agent/run",
        json={"query": "查一下最近的巡查记录", "max_steps": 3, "force_local": True},
        headers=viewer_headers,
    ).json()["data"]
    tools = [step["tool_name"] for step in data["steps"]]
    assert "query_inspections" not in tools
    assert all(step["status"] != 2 for step in data["steps"]), "不应出现被拒绝的步骤"

    # 双层防护：即使计划被绕过，execute_tool 仍按角色拦截
    me = client.get(f"{API}/auth/me", headers=viewer_headers).json()["data"]
    try:
        execute_tool("query_inspections", {"limit": 1}, me["id"])
    except BizError as exc:
        assert exc.http_status == 403
        assert exc.code == 4030
    else:  # pragma: no cover - 权限失效时直接失败
        raise AssertionError("viewer 直接调用 query_inspections 应被拒绝")


# ---------------- Agent 模型通道（function calling） ----------------
def _fake_response(content: str = "", tool_calls: list | None = None) -> dict:
    return {
        "choices": [
            {
                "index": 0,
                "message": {"role": "assistant", "content": content, "tool_calls": tool_calls or []},
            }
        ]
    }


def _fake_tool_call(name: str, arguments: dict, call_id: str = "call_1") -> dict:
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": json.dumps(arguments, ensure_ascii=False)}}


def _enable_fake_llm(monkeypatch, fake_chat):
    """把 llm 模块替换为可控假实现，验证通道机制而不依赖真实模型是否就绪。"""
    from app.services import agent as agent_service
    from app.services import platform as platform_service

    # 与库内「模型服务管理」配置解耦：强制走环境变量链路（qwen-plus / ollama），
    # 否则用户在页面配置默认服务商后，这些断言写死的模型名会失效。
    monkeypatch.setattr(
        platform_service,
        "resolve_llm",
        lambda db, kind: agent_service.settings.agent_llm if kind == "agent" else agent_service.settings.rag_llm,
    )
    monkeypatch.setattr(agent_service.llm, "available", lambda cfg: True)
    monkeypatch.setattr(agent_service.llm, "provider", lambda cfg: "fake")
    monkeypatch.setattr(agent_service.llm, "chat", fake_chat)
    # 单测环境不依赖真实 key：跳过“未配置”前置判断，直接走假模型通道
    monkeypatch.setattr(agent_service, "_unavailable_reason", lambda cfg: None)


def test_agent_model_health_reports_status(client, tech_headers):
    data = client.get(f"{API}/agent/model-health", params={"deep": False}, headers=tech_headers).json()["data"]
    assert data["label"] == "agent"
    assert data["configured"] in (True, False)
    assert data["status"] in {
        "ok",
        "disabled",
        "missing_key",
        "unreachable",
        "model_missing",
        "timeout",
        "error",
        "empty_reply",
    }
    assert data["message"]
    # 自检主模型与实际运行同源：默认服务商优先，未配置时回落 .env，故不写死 qwen-plus
    assert data["primary"]["model"]
    assert data["source"] in {"database", "env"}
    assert data["fallback"]["model"] == "qwen3:1.7b"
    assert data["active"] in {f"llm:{data['primary']['model']}", f"llm:{data['fallback']['model']}", "local"}


def test_agent_llm_function_calling_loop(client, tech_headers, monkeypatch):
    calls = {"count": 0, "models": []}

    def fake_chat(cfg, messages, tools=None, temperature=0.1, timeout=None):
        calls["count"] += 1
        calls["models"].append(cfg.model)
        assert tools, "function calling 必须传入工具定义"
        if calls["count"] == 1:
            return _fake_response(tool_calls=[_fake_tool_call("query_route_health", {"route_code": "X103"})])
        if calls["count"] == 2:
            # 第二轮能看到上一轮工具结果，才可能生成依赖参数
            assert any(msg.get("role") == "tool" for msg in messages)
            return _fake_response(
                tool_calls=[
                    _fake_tool_call(
                        "search_knowledge",
                        {"query": "X103 裂缝 养护 处置", "distress_type": "裂缝类", "top_k": 5},
                        "call_2",
                    )
                ]
            )
        return _fake_response(content="X103 已基于工具结果分析完成，并引用检索到的规范条文。")

    _enable_fake_llm(monkeypatch, fake_chat)
    data = client.post(
        f"{API}/agent/run",
        json={"query": "X103 的路况怎么样？请给出病害处置依据", "max_steps": 5},
        headers=tech_headers,
    ).json()["data"]

    assert data["plan_source"] == "llm:qwen-plus"
    assert data["llm_model"] == "qwen-plus"
    assert [step["tool_name"] for step in data["steps"]] == ["query_route_health", "search_knowledge"]
    assert all(step["latency_ms"] is not None and step["latency_ms"] >= 0 for step in data["steps"])
    assert calls["count"] == 3, "模型应在收到工具结果后再次决策，而不是只调用一次"
    assert all(model == "qwen-plus" for model in calls["models"])
    assert data["citations"], "search_knowledge 结果应转为引用"


def test_agent_falls_back_to_ollama_when_primary_fails(client, tech_headers, monkeypatch):
    """qwen-plus 失败/超时 → 本地 Ollama 兜底，plan_source 标明实际 provider。"""
    seen = {"primary": 0, "fallback": 0}

    def fake_chat(cfg, messages, tools=None, temperature=0.1, timeout=None):
        if cfg.model == "qwen-plus":
            seen["primary"] += 1
            return None  # 模拟主链路超时/不可达
        seen["fallback"] += 1
        if seen["fallback"] == 1:
            return _fake_response(tool_calls=[_fake_tool_call("query_route_health", {"route_code": "X103"})])
        return _fake_response(content="已由本地 Ollama 完成规划并给出结论。")

    _enable_fake_llm(monkeypatch, fake_chat)
    data = client.post(
        f"{API}/agent/run",
        json={"query": "X103 的路况怎么样？", "max_steps": 3},
        headers=tech_headers,
    ).json()["data"]

    assert seen["primary"] == 1 and seen["fallback"] >= 1
    assert data["plan_source"] == "llm:qwen3:1.7b"
    assert data["llm_model"] == "qwen3:1.7b"
    assert data["steps"], "Ollama 兜底仍应产出工具步骤"
    assert "降级" in (data["error_message"] or "")


def test_agent_both_models_fail_goes_local(client, tech_headers, monkeypatch):
    def fake_chat(cfg, messages, tools=None, temperature=0.1, timeout=None):
        return None

    _enable_fake_llm(monkeypatch, fake_chat)
    data = client.post(
        f"{API}/agent/run",
        json={"query": "X103 的路况怎么样？请给出病害处置依据", "max_steps": 5},
        headers=tech_headers,
    ).json()["data"]

    assert data["plan_source"] == "local"
    assert "降级" in (data["error_message"] or "")
    assert data["steps"], "降级后规则规划器仍应产出步骤"
    assert {step["tool_name"] for step in data["steps"]} >= {"query_route_health", "search_knowledge"}


def test_agent_missing_key_degrades_without_error(client, tech_headers, monkeypatch):
    """模拟 qwen-plus key 缺失：不抛错，明确提示并降级到 Ollama/规则。"""
    from app.services import agent as agent_service

    from app.services import platform as platform_service

    monkeypatch.setattr(agent_service.settings, "agent_llm_api_key", "")
    monkeypatch.setattr(agent_service.settings, "agent_llm_base_url", settings_dashscope())
    # 与库内「模型服务管理」默认服务商解耦，强制走本用例模拟的 qwen-plus 缺 key 场景
    monkeypatch.setattr(
        platform_service,
        "resolve_llm",
        lambda db, kind: agent_service.settings.agent_llm if kind == "agent" else agent_service.settings.rag_llm,
    )
    monkeypatch.setattr(agent_service.llm, "available", lambda cfg: True)
    state = {"calls": 0}

    def fake_chat(cfg, messages, tools=None, temperature=0.1, timeout=None):
        if cfg.model == "qwen-plus":
            return None  # 主链路无 key，理论上不会被调用
        state["calls"] += 1
        if state["calls"] == 1:
            return _fake_response(tool_calls=[_fake_tool_call("query_route_health", {"route_code": "X103"})])
        return _fake_response(content="本地兜底完成。")

    monkeypatch.setattr(agent_service.llm, "chat", fake_chat)
    data = client.post(
        f"{API}/agent/run",
        json={"query": "X103 的路况怎么样？", "max_steps": 3},
        headers=tech_headers,
    ).json()["data"]
    assert data["plan_source"] in {"llm:qwen-plus", "llm:qwen3:1.7b", "local"}
    assert "API Key" in (data["error_message"] or "") or "未配置" in (data["error_message"] or "")
    assert data["steps"], "降级到 Ollama 后仍应产出工具步骤"


def settings_dashscope() -> str:
    return "https://dashscope.aliyuncs.com/compatible-mode/v1"


def test_agent_llm_permission_denied_is_fed_back(client, viewer_headers, monkeypatch):
    calls = {"count": 0}

    def fake_chat(cfg, messages, tools=None, temperature=0.1, timeout=None):
        calls["count"] += 1
        if calls["count"] == 1:
            return _fake_response(tool_calls=[_fake_tool_call("query_inspections", {"limit": 5})])
        # 第二轮应能看到拒绝原因
        tool_messages = [msg for msg in messages if msg.get("role") == "tool"]
        assert tool_messages and "无权" in tool_messages[-1]["content"]
        return _fake_response(content="当前账号无权查询巡查记录，请使用技术员或管理员账号。")

    _enable_fake_llm(monkeypatch, fake_chat)
    data = client.post(
        f"{API}/agent/run",
        json={"query": "查一下最近的巡查记录", "max_steps": 3},
        headers=viewer_headers,
    ).json()["data"]

    assert data["plan_source"] == "llm:qwen-plus"
    denied = [step for step in data["steps"] if step["status"] == 2]
    assert denied, "viewer 调 query_inspections 必须被拒绝并记录"
    assert data["status"] != 0


def _real_model_ready(client, headers, deep: bool = True) -> dict:
    health = client.get(f"{API}/agent/model-health", params={"deep": deep}, headers=headers).json()["data"]
    return health


def test_agent_real_qwen_plus_health(client, tech_headers):
    health = _real_model_ready(client, tech_headers)
    if health["primary"]["status"] != "ok":
        pytest.skip(f"{health['primary']['model']} 不可用（{health['primary']['status']}）：{health['primary']['message']}")


def test_agent_real_qwen_plus_plans_tools(client, tech_headers):
    health = _real_model_ready(client, tech_headers, deep=False)
    if health["primary"]["status"] != "ok":
        pytest.skip(f"{health['primary']['model']} 不可用（{health['primary']['status']}）：{health['primary']['message']}")
    data = client.post(
        f"{API}/agent/run",
        json={"query": "X103 的路况怎么样？请给出病害处置依据", "max_steps": 5},
        headers=tech_headers,
    ).json()["data"]
    assert data["plan_source"].startswith("llm:")
    assert data["steps"], "真实模型应至少选择一个工具"
    tools = [step["tool_name"] for step in data["steps"]]
    assert "query_route_health" in tools or "search_knowledge" in tools


# ---------------- 业务约束 ----------------
def test_order_finish_requires_receipt(client, tech_headers):
    listing = client.get(f"{API}/work-orders", params={"status": 0, "page_size": 1}, headers=tech_headers).json()["data"]
    if not listing["list"]:
        pytest.skip("当前没有已派发工单，跳过回执校验")
    order_no = listing["list"][0]["order_no"]
    resp = client.put(
        f"{API}/work-orders/{order_no}/status",
        json={"action": "finish", "receipt_no": "  "},
        headers=tech_headers,
    )
    assert resp.status_code == 400
    assert resp.json()["code"] == 4001
    # 数据未被修改
    assert client.get(f"{API}/work-orders/{order_no}", headers=tech_headers).json()["data"]["status"] == 0


def test_system_requires_admin(client, tech_headers):
    assert client.get(f"{API}/system/users", headers=tech_headers).status_code == 403


def test_admin_user_and_audit(client, admin_headers):
    users = client.get(f"{API}/system/users", headers=admin_headers).json()["data"]
    assert users["total"] >= 4
    logs = client.get(f"{API}/system/audit-logs", headers=admin_headers).json()["data"]
    assert logs["total"] > 0


def test_report_json_available(client, tech_headers):
    data = client.get(f"{API}/knowledge/eval", headers=tech_headers).json()["data"]
    assert data["available"] is True
    metrics = data["metrics"]
    assert metrics["hit_rate"] >= 0.75
    assert metrics["supported_rate"] >= 0.75
    assert metrics["refuse_rate"] >= 0.75


# ---------------- 边界参数回归（2026-11-04 调试修复） ----------------
def test_invalid_date_filter_returns_400(client, tech_headers):
    """date_from/date_to 非法时必须是 400，而不是被 ValueError 冒成 500。"""
    resp = client.get(f"{API}/inspections", params={"date_from": "not-a-date"}, headers=tech_headers)
    assert resp.status_code == 400
    assert resp.json()["code"] == 4000


def test_invalid_plan_month_returns_400(client, tech_headers):
    """2026-13 这类不存在月份必须被业务校验拦下。"""
    resp = client.post(
        f"{API}/plans/suggest",
        json={"route_code": "X101", "plan_month": "2026-13"},
        headers=tech_headers,
    )
    assert resp.status_code == 400
    assert resp.json()["code"] == 4000


def test_extract_cleans_out_of_range_quantity(monkeypatch):
    """模型返回越界/非数值数量时应置空并标记人工，不能抛异常。"""
    from types import SimpleNamespace

    from app.core.db import SessionLocal
    from app.schemas import ExtractData
    from app.services import extractor, llm

    record = SimpleNamespace(
        record_id="XJ-TEST-EXTRACT",
        raw_text="X101线K12+350处发现一条横向裂缝，宽约7500毫米，长6.5米",
        route_code="X101",
        stk_raw=None,
    )

    def fake_chat(*_args, **_kwargs):
        payload = {
            "route_code": "X101",
            "stk": "K12+350",
            "distress_type": "裂缝类",
            "severity": "中",
            "quantity": {"length_m": 6.5, "width_mm": 7500, "area_m2": None, "depth_mm": None},
            "suggestion": "灌缝处理",
            "confidence": 0.9,
        }
        return {"choices": [{"message": {"content": json.dumps(payload, ensure_ascii=False)}}]}

    monkeypatch.setattr(llm, "available", lambda _cfg: True)
    monkeypatch.setattr(llm, "chat", fake_chat)

    with SessionLocal() as db:
        result = extractor.extract(db, record)

    assert result["fields"]["quantity"]["width_mm"] is None
    assert result["need_manual"] is True
    assert any(reason.startswith("quantity_invalid") for reason in result["manual_reasons"])
    # 响应模型必须能通过校验（否则接口会 500）
    ExtractData(
        record_id=record.record_id,
        fields=result["fields"],
        confidence=result["confidence"],
        need_manual=result["need_manual"],
        manual_reasons=result["manual_reasons"],
    )


def test_build_extract_data_falls_back_on_validation_error():
    """即使上游给出非法字段，响应构建也必须降级而不是抛异常（历史 500 的直接防线）。"""
    from types import SimpleNamespace

    from app.api.inspections import _build_extract_data
    from app.core.db import SessionLocal

    record = SimpleNamespace(
        record_id="XJ-TEST-FALLBACK",
        raw_text="X101线K12+350处裂缝，宽约3毫米，长约6米",
        route_code="X101",
        stk_raw="K12+350",
    )
    bad_result = {
        "record_id": record.record_id,
        "fields": {
            "route_code": "X101",
            "stk": "K12+350",
            "distress_type": "裂缝类",
            "severity": "中",
            "quantity": {"length_m": 6.0, "width_mm": 7500, "area_m2": None, "depth_mm": None},
            "spec_ref": None,
            "suggestion": "灌缝",
        },
        "confidence": 0.9,
        "need_manual": False,
        "manual_reasons": [],
        "clause_matched": False,
        "engine": "llm",
    }
    with SessionLocal() as db:
        data = _build_extract_data(db, record, bad_result)

    assert data["need_manual"] is True
    assert "schema_validation_failed" in data["manual_reasons"]
    assert data["engine"] == "rule"


def test_search_weight_parameter_changes_ranking(client, tech_headers):
    """检索权重可调：bm25_weight=0 与 1 的分项得分应不同，且响应回显实际权重。"""
    payload = {"query": "沥青路面坑槽修补要求", "top_k": 5}
    keyword = client.post(f"{API}/knowledge/search", json={**payload, "bm25_weight": 1.0}, headers=tech_headers).json()["data"]
    semantic = client.post(f"{API}/knowledge/search", json={**payload, "bm25_weight": 0.0}, headers=tech_headers).json()["data"]
    assert keyword["weights"] == {"bm25": 1.0, "vector": 0.0}
    assert semantic["weights"] == {"bm25": 0.0, "vector": 1.0}
    assert keyword["hits"] and semantic["hits"]
    assert keyword["hits"][0]["score"] != semantic["hits"][0]["score"]


def test_knowledge_file_update_syncs_index(client, tech_headers, admin_headers):
    """R-08：更新资料后旧分块失效，新检索不再返回旧内容。"""
    old_text = "甘谷云路测试资料旧版本：本段仅用于验证索引同步的旧内容关键词甲乙丙。"
    new_text = "甘谷云路测试资料新版本：本段仅用于验证索引同步的新内容关键词丁戊己。"
    files = {"file": ("sync_test.txt", old_text.encode("utf-8"), "text/plain")}
    created = client.post(f"{API}/knowledge/files", files=files, headers=admin_headers).json()["data"]["file"]
    file_no = created["file_no"]
    try:
        old_hit = client.post(
            f"{API}/knowledge/search", json={"query": "旧内容关键词甲乙丙", "top_k": 5}, headers=tech_headers
        ).json()["data"]["hits"]
        assert any(hit["chunk_no"].startswith(file_no) for hit in old_hit), "新入库资料应可被检索到"

        # 收紧后：技术员写操作应被拒绝（仅管理员）
        denied = client.put(
            f"{API}/knowledge/files/{file_no}",
            files={"file": ("sync_test.txt", new_text.encode("utf-8"), "text/plain")},
            headers=tech_headers,
        )
        assert denied.status_code == 403

        updated = client.put(
            f"{API}/knowledge/files/{file_no}",
            files={"file": ("sync_test.txt", new_text.encode("utf-8"), "text/plain")},
            headers=admin_headers,
        ).json()
        assert updated["code"] == 0, updated
        assert updated["data"]["file"]["chunk_count"] >= 1

        stale = client.post(
            f"{API}/knowledge/search", json={"query": "旧内容关键词甲乙丙", "top_k": 10}, headers=tech_headers
        ).json()["data"]["hits"]
        fresh = client.post(
            f"{API}/knowledge/search", json={"query": "新内容关键词丁戊己", "top_k": 10}, headers=tech_headers
        ).json()["data"]["hits"]
        assert all("甲乙丙" not in hit["content"] for hit in stale), "旧分块不应再进入检索结果"
        assert any("丁戊己" in hit["content"] for hit in fresh), "更新后的分块应可检索"
    finally:
        client.delete(f"{API}/knowledge/files/{file_no}", headers=admin_headers)


def test_agent_runs_scoped_to_owner(client, tech_headers, viewer_headers, admin_headers):
    """C-04：Agent 运行记录属个人数据，非管理员不得跨账号查看。"""
    run = client.post(
        f"{API}/agent/run",
        json={"query": "查一下 X101 的路况", "force_local": True, "max_steps": 2},
        headers=viewer_headers,
    ).json()["data"]
    run_no = run["run_no"]

    others = client.get(f"{API}/agent/runs/{run_no}", headers=tech_headers)
    assert others.status_code == 403
    assert others.json()["code"] == 4030

    owner = client.get(f"{API}/agent/runs/{run_no}", headers=viewer_headers)
    assert owner.status_code == 200

    admin = client.get(f"{API}/agent/runs/{run_no}", headers=admin_headers)
    assert admin.status_code == 200

    me = client.get(f"{API}/auth/me", headers=viewer_headers).json()["data"]
    listed = client.get(f"{API}/agent/runs", headers=viewer_headers).json()["data"]
    assert listed["scope"] == "self"
    assert all(item["actor_id"] == me["id"] for item in listed["list"])


def test_agent_run_record_is_scrubbed(client, tech_headers, viewer_headers):
    """A-07：运行记录对外展示时对 key/token 等敏感串脱敏。"""
    from app.api.agent_api import _scrub

    masked = _scrub({"tool_input": {"api_key": "sk-1234567890abcdef", "note": "Bearer abc.def.ghi"}})
    assert "sk-1234567890abcdef" not in json.dumps(masked, ensure_ascii=False)
    assert "***" in json.dumps(masked, ensure_ascii=False)


def test_strip_contradictory_refusal_keeps_real_answer():
    """有引用又追加“资料不足”的整句会误导评审，应删除该句但保留实体回答。"""
    from app.services.knowledge import _strip_contradictory_refusal

    raw = (
        "根据资料 [1]，坑槽深度大于等于 30mm 时应切割成规则形状、清理基层后分层压实。\n\n"
        "现有资料不足以回答坑槽深度30mm的具体修补方法。"
    )
    cleaned = _strip_contradictory_refusal(raw)
    assert "现有资料不足" not in cleaned
    assert "分层压实" in cleaned

    pure_refusal = "现有资料不足以回答该问题。"
    assert _strip_contradictory_refusal(pure_refusal) == pure_refusal


def test_inspection_create_is_idempotent(client, tech_headers):
    """C-06：同一幂等键重复提交不应产生两条巡查记录（响应体含 datetime 也要能入库）。"""
    import uuid

    key = f"pytest-{uuid.uuid4()}"
    payload = {
        "route_code": "X101",
        "raw_text": "X101线K12+390处沥青路面坑槽，深约30mm，面积约0.8平方米，用于幂等测试。",
        "stk_raw": "K12+390",
        "photo_count": 0,
    }
    headers = {**tech_headers, "Idempotency-Key": key}
    first = client.post(f"{API}/inspections", json=payload, headers=headers)
    second = client.post(f"{API}/inspections", json=payload, headers=headers)
    assert first.status_code == 200 and second.status_code == 200
    assert first.json()["data"]["record_id"] == second.json()["data"]["record_id"]
    client.delete(f"{API}/inspections/{first.json()['data']['record_id']}", headers=tech_headers)


def test_agent_run_idempotent_returns_same_run(client, tech_headers):
    """C-06 / C-05：Agent 运行带幂等键重复提交，返回同一条运行记录而非重复执行。"""
    import uuid

    key = f"pytest-{uuid.uuid4()}"
    headers = {**tech_headers, "Idempotency-Key": key}
    payload = {"query": "X101 的路况", "force_local": True, "max_steps": 2}
    first = client.post(f"{API}/agent/run", json=payload, headers=headers)
    second = client.post(f"{API}/agent/run", json=payload, headers=headers)
    assert first.status_code == 200 and second.status_code == 200
    assert first.json()["data"]["run_no"] == second.json()["data"]["run_no"]


def test_tool_specs_filtered_by_role():
    """A-04：交给模型的工具清单必须按角色裁剪，不能把无权工具暴露给模型。"""
    from app.services.agent import TOOLS, _local_plan, _tool_specs_for_llm

    viewer_tools = {spec["function"]["name"] for spec in _tool_specs_for_llm("viewer")}
    admin_tools = {spec["function"]["name"] for spec in _tool_specs_for_llm("admin")}

    assert "query_inspections" not in viewer_tools
    assert "calculate_metrics" not in viewer_tools
    assert viewer_tools <= set(TOOLS)
    assert admin_tools == set(TOOLS)

    # 规则规划同样不能把无权工具排进计划
    viewer_plan = [step["tool"] for step in _local_plan("本月工单闭环率怎么样", "viewer")]
    admin_plan = [step["tool"] for step in _local_plan("本月工单闭环率怎么样", "admin")]
    assert "calculate_metrics" not in viewer_plan
    assert "calculate_metrics" in admin_plan
    # 计划被裁剪后不能为空，否则运行没有任何可执行动作
    assert viewer_plan


def test_system_prompt_scoped_to_role():
    """A-04：提示词与工具清单必须同时裁剪，否则模型会照提示词调用无权工具。"""
    from app.services.agent import TOOL_HINTS, _system_prompt

    viewer_prompt = _system_prompt("viewer")
    admin_prompt = _system_prompt("admin")

    assert "→ calculate_metrics" not in viewer_prompt
    assert "→ query_inspections" not in viewer_prompt
    assert "权限说明" in viewer_prompt
    assert "→ calculate_metrics" in admin_prompt
    for name in TOOL_HINTS:
        assert f"→ {name}" in admin_prompt
