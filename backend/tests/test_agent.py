"""Agent 问答测试：工具清单、多步依赖、角色权限、function calling 循环、三级降级、运行记录隔离。"""
from __future__ import annotations

import json

import pytest

from conftest import API


# ---------------- 工具清单与角色权限 ----------------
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


# ---------------- 执行链路 ----------------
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


# ---------------- 模型通道（function calling） ----------------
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


# ---------------- 真实模型（可用时执行，否则跳过） ----------------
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
    # 主模型偶发超时/限流会降级到本地 Ollama（qwen3:1.7b）。小模型的工具选择不稳定，
    # 此时本用例的意图（真实大模型自主选工具）并未被真正验证，跳过而非判红，
    # 避免真实模型链路的瞬时抖动造成偶发红灯。
    if data["plan_source"] != f"llm:{health['primary']['model']}":
        pytest.skip(f"本次实际由 {data['plan_source']} 完成（非主模型），工具选择不作为断言依据")
    assert data["steps"], "真实模型应至少选择一个工具"
    tools = [step["tool_name"] for step in data["steps"]]
    assert "query_route_health" in tools or "search_knowledge" in tools


# ---------------- 运行记录（归属隔离 / 脱敏 / 幂等） ----------------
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
