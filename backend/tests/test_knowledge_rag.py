"""RAG 检索与知识库测试：混合检索、引用可核验、资料外拒答、模型自检、索引同步。"""
from __future__ import annotations

from conftest import API


# ---------------- 知识库底座 ----------------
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


def test_search_weight_parameter_changes_ranking(client, tech_headers):
    """检索权重可调：bm25_weight=0 与 1 的分项得分应不同，且响应回显实际权重。"""
    payload = {"query": "沥青路面坑槽修补要求", "top_k": 5}
    keyword = client.post(f"{API}/knowledge/search", json={**payload, "bm25_weight": 1.0}, headers=tech_headers).json()["data"]
    semantic = client.post(f"{API}/knowledge/search", json={**payload, "bm25_weight": 0.0}, headers=tech_headers).json()["data"]
    assert keyword["weights"] == {"bm25": 1.0, "vector": 0.0}
    assert semantic["weights"] == {"bm25": 0.0, "vector": 1.0}
    assert keyword["hits"] and semantic["hits"]
    assert keyword["hits"][0]["score"] != semantic["hits"][0]["score"]


# ---------------- 问答与拒答 ----------------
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


def test_strip_contradictory_refusal_keeps_real_answer():
    """有引用又追加"资料不足"的整句会误导评审，应删除该句但保留实体回答。"""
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


# ---------------- 模型自检（链路隔离） ----------------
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


# ---------------- 评估报告与索引同步 ----------------
def test_report_json_available(client, tech_headers):
    data = client.get(f"{API}/knowledge/eval", headers=tech_headers).json()["data"]
    assert data["available"] is True
    metrics = data["metrics"]
    assert metrics["hit_rate"] >= 0.75
    assert metrics["supported_rate"] >= 0.75
    assert metrics["refuse_rate"] >= 0.75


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
