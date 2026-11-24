"""智能体平台支撑服务：模型服务商 / 编排配置 / 问答评估。

职责：
- 模型服务商（t_model_provider）：密钥混淆存取、供应商预置、默认服务商解析；
  解析出的 LLMConfig 供 RAG 问答与 Agent 规划链路使用（未配置时回落到环境变量链路）。
- 编排配置（t_orchestration_config）：单行配置，问答链路实时读取（提示词 / 温度 / K / 检索开关）。
- 问答评估（t_eval_case / t_eval_run）：固定用例逐题判定检索命中与引用支撑，全部本地执行。
"""
from __future__ import annotations

import base64
import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import LLMConfig, settings
from app.core.db import SessionLocal
from app.models.entities import EvalCase, EvalRun, ModelProvider, OrchestrationConfig
from app.services import knowledge, llm

# 密钥混淆密钥（与 JWT 密钥同源，仅防数据库文件被直接翻看，非强加密；接口永不回显原文）
_OBFUSCATE_SECRET = settings.jwt_secret.encode("utf-8")

DEFAULT_AGENT_NAME = "甘谷云路学习助手"
# 编排页默认系统提示词。注意：knowledge.answer_question 在编排提示词非空时会用它
# 整体替换内置 SYSTEM_PROMPT，因此这里必须自带「引用编号 + 防编造」约束，与内置模板等效。
DEFAULT_SYSTEM_PROMPT = """你是「甘谷云路」公路养护智能助手，服务对象是甘谷县公路养护管理站的技术人员。

回答要求：
1. 优先依据知识库检索到的规范条文与上传资料作答，逐条标注引用编号（如 [1]）及条文出处（规范编号 + 条号）。
2. 资料中有依据时，直接给出结论、处置措施和条文编号，不要再声明“资料不足”。
3. 完全找不到可用依据时，才回答“现有资料不足以回答”，且不得编造条文号、数值或结论。
4. 涉及现场处置建议时，给出可操作步骤，并提示按《公路养护安全作业规程》布设作业区。
5. 可调用路况查询、气象、巡查等业务工具获取实时信息辅助判断；工具数据与现行规范冲突时，以规范为准并说明差异。
6. 回答简明、分点，使用中文。"""

# ---- 可视化拖拽编排图 ----
# 默认 3 节点链路：接收问题 → 知识检索 → 组装回答。前端在后端无图时按此渲染。
# 节点 kind 决定其在问答链路中的语义映射：
#   input     接收问题（固定）
#   retrieval 知识检索（对应 retrieval_enabled / top_k）
#   llm       组装回答（对应 system_prompt / temperature）
#   tool      业务工具扩展（纯可视化占位，提示模型可调用工具）
#   output    输出结果（固定）
DEFAULT_GRAPH: dict = {
    "nodes": [
        {"id": "n_input", "kind": "input", "label": "接收问题", "x": 60, "y": 150, "fixed": True},
        {"id": "n_retrieval", "kind": "retrieval", "label": "知识检索", "x": 300, "y": 150},
        {"id": "n_llm", "kind": "llm", "label": "组装回答", "x": 540, "y": 150, "fixed": True},
        {"id": "n_output", "kind": "output", "label": "输出结果", "x": 780, "y": 150, "fixed": True},
    ],
    "edges": [
        {"id": "e1", "from": "n_input", "to": "n_retrieval"},
        {"id": "e2", "from": "n_retrieval", "to": "n_llm"},
        {"id": "e3", "from": "n_llm", "to": "n_output"},
    ],
}

_ALLOWED_KINDS = {"input", "retrieval", "llm", "tool", "output"}
# 节点 config 白名单：仅基础标量，避免任意结构入库
_NODE_CONFIG_KEYS = {"top_k", "system_prompt", "temperature", "tool_name", "remark"}


def _normalize_config(raw) -> dict:
    """收敛节点配置为安全标量字典。"""
    if not isinstance(raw, dict):
        return {}
    cfg: dict = {}
    for key in _NODE_CONFIG_KEYS:
        if key not in raw:
            continue
        val = raw[key]
        if key == "top_k":
            cfg[key] = int(_safe_num(val, 3, 1, 10))
        elif key == "temperature":
            cfg[key] = round(_safe_num(val, 0.3, 0.0, 1.0), 2)
        elif isinstance(val, (str, int, float)):
            cfg[key] = str(val)[:200]
    return cfg


def _normalize_graph(raw: dict | None) -> dict | None:
    """把前端传入的图结构收敛为安全白名单，避免超大 payload / 任意字段入库。
    返回 None 表示不修改；返回 dict 表示写库。"""
    if not isinstance(raw, dict):
        return None
    nodes_raw = raw.get("nodes")
    edges_raw = raw.get("edges")
    if not isinstance(nodes_raw, list) or not isinstance(edges_raw, list):
        return None
    # 上限保护：节点 <= 40，边 <= 80，label <= 60 字符
    nodes: list[dict] = []
    seen_ids: set[str] = set()
    for item in nodes_raw[:40]:
        if not isinstance(item, dict):
            continue
        nid = str(item.get("id") or "").strip()[:64]
        kind = str(item.get("kind") or "").strip()
        if not nid or nid in seen_ids or kind not in _ALLOWED_KINDS:
            continue
        seen_ids.add(nid)
        node = {
            "id": nid,
            "kind": kind,
            "label": str(item.get("label") or kind)[:60],
            "x": _safe_num(item.get("x"), 0.0, -100000, 100000),
            "y": _safe_num(item.get("y"), 0.0, -100000, 100000),
        }
        if item.get("fixed"):
            node["fixed"] = True
        disabled = item.get("disabled")
        if isinstance(disabled, bool):
            node["disabled"] = disabled
        cfg = _normalize_config(item.get("config"))
        if cfg:
            node["config"] = cfg
        nodes.append(node)

    edges: list[dict] = []
    seen_edges: set[tuple[str, str]] = set()
    for item in edges_raw[:80]:
        if not isinstance(item, dict):
            continue
        src = str(item.get("from") or "").strip()[:64]
        dst = str(item.get("to") or "").strip()[:64]
        # 两端必须是已接受的节点，剔除悬空边（含指向被拒绝节点的边）
        if not src or not dst or src == dst or (src, dst) in seen_edges:
            continue
        if src not in seen_ids or dst not in seen_ids:
            continue
        seen_edges.add((src, dst))
        edges.append({"id": f"e_{len(edges) + 1}", "from": src, "to": dst})
    return {"nodes": nodes, "edges": edges}


def _safe_num(value, default: float, low: float, high: float) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    return min(max(num, low), high)


def graph_from_row(row: OrchestrationConfig | None) -> dict:
    """读取图；无图 / 解析失败回退默认图（不修改库）。"""
    if row and row.graph_json:
        try:
            parsed = json.loads(row.graph_json)
            if isinstance(parsed, dict) and isinstance(parsed.get("nodes"), list):
                return parsed
        except (ValueError, TypeError):
            pass
    return json.loads(json.dumps(DEFAULT_GRAPH))  # 深拷贝，避免调用方改动污染常量

VENDOR_PRESETS: dict[str, dict] = {
    "deepseek": {
        "name": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
    },
    "dashscope": {
        "name": "通义千问",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
    },
    "custom": {
        "name": "",
        "base_url": "",
        "model": "",
    },
}


# ---------------- 密钥混淆 ----------------


def mask_key(api_key: str) -> str:
    """XOR + base64 混淆存储。"""
    if not api_key:
        return ""
    raw = api_key.encode("utf-8")
    mixed = bytes(b ^ _OBFUSCATE_SECRET[i % len(_OBFUSCATE_SECRET)] for i, b in enumerate(raw))
    return base64.b64encode(mixed).decode("ascii")


def unmask_key(stored: str) -> str:
    if not stored:
        return ""
    try:
        mixed = base64.b64decode(stored.encode("ascii"))
    except Exception:  # noqa: BLE001 — 兼容历史明文
        return stored
    raw = bytes(b ^ _OBFUSCATE_SECRET[i % len(_OBFUSCATE_SECRET)] for i, b in enumerate(mixed))
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return stored


# ---------------- 模型服务商 ----------------


def provider_presets() -> dict[str, dict]:
    return {key: dict(value) for key, value in VENDOR_PRESETS.items()}


def get_default_provider(db: Session) -> ModelProvider | None:
    return db.scalar(
        select(ModelProvider).where(
            ModelProvider.is_default == 1,
            ModelProvider.enabled == 1,
            ModelProvider.is_deleted == 0,
        )
    )


def resolve_llm(db: Session, kind: str) -> LLMConfig:
    """解析某条链路当前应使用的模型配置：默认服务商优先，否则回落环境变量链路。"""
    row = get_default_provider(db)
    if row and row.base_url and row.model:
        return LLMConfig(
            label=kind,
            provider="openai_compatible",
            base_url=row.base_url,
            model=row.model,
            api_key=unmask_key(row.api_key),
            timeout=settings.agent_llm_timeout,
        )
    return settings.rag_llm if kind == "rag" else settings.agent_llm


def clear_default(db: Session, keep_id: int | None = None) -> None:
    stmt = select(ModelProvider).where(ModelProvider.is_default == 1, ModelProvider.is_deleted == 0)
    for row in db.scalars(stmt):
        if keep_id is None or row.id != keep_id:
            row.is_default = 0


# ---------------- 编排配置 ----------------


def get_orchestration(db: Session) -> OrchestrationConfig | None:
    """单行配置；不存在返回 None（链路按内置默认执行，行为与历史版本一致）。"""
    return db.scalar(select(OrchestrationConfig).order_by(OrchestrationConfig.id).limit(1))


def save_orchestration(db: Session, payload: dict) -> OrchestrationConfig:
    row = get_orchestration(db)
    if row is None:
        row = OrchestrationConfig()
        db.add(row)
    row.agent_name = (payload.get("agent_name") or DEFAULT_AGENT_NAME).strip()[:50]
    prompt = (payload.get("system_prompt") or "").strip()
    row.system_prompt = prompt[:4000] or None
    row.temperature = min(max(float(payload.get("temperature") or 0.3), 0.0), 1.0)
    row.retrieval_enabled = 1 if payload.get("retrieval_enabled", True) else 0
    row.top_k = min(max(int(payload.get("top_k") or 3), 1), 10)

    # 图结构：payload 带 graph 时规范化入库；不带则保留原图。
    if "graph" in payload and payload.get("graph") is not None:
        graph = _normalize_graph(payload.get("graph"))
        if graph is not None:
            row.graph_json = json.dumps(graph, ensure_ascii=False)

    db.commit()
    db.refresh(row)
    return row


# ---------------- 问答评估 ----------------

# ---- 11 条机器规则矩阵（编号与名称照智矿云 RULE_META 原文，1-6 为默认实现标注 default）----
# 判定语义保持一致，但口径改用甘谷云路字段：hit / grounded+n_cites / oos_ok / refused /
# answer / top1_score+top_scores，见 _eval_rules() 的逐条适配说明。
RULE_META = {
    "1": ("检索召回非空", True),
    "2": ("Top1 语义分 ≥ 0.30", True),
    "3": ("引用非空且格式合规", True),
    "4": ("答案长度合理(10~2000)", True),
    "5": ("答案覆盖预期依据实体", True),
    "6": ("置信度非兜底(low)", True),
    "7": ("引用无重复 chunk", False),
    "8": ("引用编号真实(防编造)", False),
    "9": ("未出现禁止表述", False),
    "10": ("概览类不触发深度检索", False),  # 系统无深度检索机制，按设计不适用(n/a)
    "11": ("非空库未出现兜底话术", False),
}
RULE_IDS = [str(i) for i in range(1, 12)]
VEC_FLOOR = 0.30  # R2：Top1 分数可信阈值（与智矿云语义阈值一致）

# R9：系统绝不该吐出的表述
FORBIDDEN = ["作为人工智能", "我是AI模型", "我的训练数据", "根据我的知识库以外"]
# R11：非空库场景的系统兜底话术（资料外题不判此条）。
# 甘谷云路适配：取 knowledge.answer_question 在拒答 / 降级编排 / 模型链路缺失时实际会输出的话术。
FALLBACK = [
    "现有资料不足以回答",
    "检索未命中相关片段",
    "知识检索节点已在",
    "RAG 模型链路未配置",
    "调用失败，已降级为抽取式回答",
]


def rule_meta() -> dict:
    """11 条规则的编号 / 名称 / 是否默认实现，供前端规则面板与 Markdown 报告使用。"""
    return {rid: {"label": label, "default": default} for rid, (label, default) in RULE_META.items()}


def _eval_rules(
    *,
    is_oos: bool,
    with_answer: bool,
    hit: bool,
    grounded: bool | None,
    oos_ok: bool | None,
    refused: bool | None,
    n_cites: int,
    answer: str,
    top1_score: float | None,
    top_scores: list[dict],
    citations: list[dict],
    expect_keywords: list[str],
    mode: str | None,
) -> dict:
    """11 条机器规则判定，返回 {"1": {"pass": bool, "na": bool, "note": str}, ...}。

    编号 / 名称与智矿云 RULE_META 完全一致；判定改用甘谷云路字段适配：
    - 命中用 hit，有依据用 grounded / n_cites，资料外用 oos_ok，拒答用 refused；
    - 答案文本用 answer，检索分数用 top1_score / top_scores。
    不适用的规则一律 na=True 且 pass=False，不硬造失败。
    """

    def mk(passed: bool | None, note: str = "") -> dict:
        # passed=None 表示不适用(n/a)
        if passed is None:
            return {"pass": False, "na": True, "note": note or "按设计不适用"}
        return {"pass": bool(passed), "na": False, "note": note}

    ans = answer or ""
    r: dict[str, dict] = {}

    # ---- 默认规则 1-6（通用 RAG 质量门禁）----
    # R1 检索召回非空：用 hit 判定；资料外题本就不判检索命中（智矿云置 n/a）
    if is_oos:
        r["1"] = mk(None, f"资料外题不判定检索命中（资料外诚实处理 oos_ok={oos_ok}）")
    else:
        r["1"] = mk(bool(hit) or bool(top_scores), f"检索命中(hit)={hit}，Top 候选 {len(top_scores)} 条")

    # R2 Top1 语义分 ≥ 0.30：甘谷云路以 Top1 融合分（top1_score）近似语义分
    if is_oos:
        r["2"] = mk(None, "资料外题不判定 Top1 分数")
    elif top1_score is None:
        r["2"] = mk(None, "无召回，无法判定 Top1 分数")
    else:
        r["2"] = mk(top1_score >= VEC_FLOOR, f"Top1 分数 {top1_score}（阈值 {VEC_FLOOR}）")

    # R3 引用非空且格式合规：引用须带来源与正文，等价于「citation_count / citations」
    if not with_answer or is_oos:
        r["3"] = mk(None, f"未开启离线问答或资料外题，不判定引用（oos_ok={oos_ok}）")
    else:
        ok = n_cites > 0 and all(c.get("source") and c.get("content") for c in citations)
        r["3"] = mk(ok, f"引用 {n_cites} 条，来源/正文完整={ok}，有依据(grounded)={grounded}")

    # R4 答案长度合理(10~2000)
    if not with_answer:
        r["4"] = mk(None, "未开启离线问答，不判定答案长度")
    else:
        r["4"] = mk(10 <= len(ans) <= 2000, f"答案长度 {len(ans)} 字")

    # R5 答案覆盖预期依据实体：预期关键词出现在答案或引用来源中
    if not with_answer or is_oos or not expect_keywords:
        r["5"] = mk(None, "未开启离线问答 / 资料外题 / 无预期关键词，不适用")
    else:
        hay = ans + " " + " ".join(str(c.get("source") or "") for c in citations)
        matched = [kw for kw in expect_keywords if kw in hay]
        r["5"] = mk(bool(matched), f"命中预期关键词 {matched or '无'}")

    # R6 置信度非兜底(low)：甘谷云路无 confidence 字段，用「非拒答且非无证据/检索关闭兜底模式」近似
    if not with_answer or is_oos:
        r["6"] = mk(None, "未开启离线问答或资料外题，不判定置信度")
    else:
        low = bool(refused) or (mode in ("no_evidence", "no_retrieval"))
        r["6"] = mk(not low, f"mode={mode or '—'}，refused={bool(refused)}")

    # ---- 文档规则 7-11 ----
    # R7 引用无重复 chunk
    if not with_answer or not citations:
        r["7"] = mk(None, "无引用，不判定重复 chunk")
    else:
        keys = [c.get("chunk_no") for c in citations]
        r["7"] = mk(len(keys) == len(set(keys)), f"引用 chunk_no {keys}")

    # R8 引用编号真实(防编造)：甘谷云路引用由后端按召回片段构造，
    # 逐条校验编号连续且均指向真实 chunk_no / 来源，防止拼造引用
    if not with_answer or not citations:
        r["8"] = mk(None, "无引用，不判定防编造")
    else:
        ok = all(c.get("index") == i + 1 for i, c in enumerate(citations)) and all(
            c.get("chunk_no") and c.get("source") for c in citations
        )
        r["8"] = mk(ok, "引用编号连续且均指向真实 chunk_no/来源")

    # R9 未出现禁止表述
    if not with_answer:
        r["9"] = mk(None, "未开启离线问答，不判定禁止表述")
    else:
        bad = [w for w in FORBIDDEN if w in ans]
        r["9"] = mk(not bad, f"命中禁止表述 {bad or '无'}")

    # R10 概览类不触发深度检索：系统无深度检索机制，按设计不适用
    r["10"] = mk(None, "系统无深度检索机制，按设计不适用(n/a)")

    # R11 非空库未出现兜底话术（资料外题不判此条）
    if not with_answer or is_oos:
        r["11"] = mk(None, "未开启离线问答或资料外题，不判定兜底话术")
    else:
        bad = [w for w in FALLBACK if w in ans]
        r["11"] = mk(not bad, f"命中兜底话术 {bad or '无'}")

    return r


def aggregate_rules(rows: list[dict]) -> tuple[dict, float | None]:
    """按智矿云口径聚合 11 条规则：{rid: {pass, fail, na}} 与整体 machine_pass_rate。

    通过率 = 所有非 n/a 的「题×规则」判定中通过数 / 判定总数；无有效判定返回 None。
    兼容升级前的历史运行记录（rules 为 list 或缺失）：该行 11 条规则全部记 na。
    """
    rules_summary = {rid: {"pass": 0, "fail": 0, "na": 0} for rid in RULE_IDS}
    mp_total = mp_pass = 0
    for row in rows or []:
        rules = row.get("rules") if isinstance(row, dict) else None
        if not isinstance(rules, dict):
            rules = {}
        for rid in RULE_IDS:
            v = rules.get(rid)
            if not isinstance(v, dict) or v.get("na"):
                rules_summary[rid]["na"] += 1
                continue
            if v.get("pass"):
                rules_summary[rid]["pass"] += 1
                mp_pass += 1
            else:
                rules_summary[rid]["fail"] += 1
            mp_total += 1
    return rules_summary, (round(mp_pass / mp_total, 4) if mp_total else None)


def _split_keywords(raw: str | None) -> list[str]:
    if not raw:
        return []
    for sep in ("、", "，", ",", ";", "；", " "):
        raw = raw.replace(sep, "|")
    return [item for item in (part.strip() for part in raw.split("|")) if item]


def _case_hit_ok(case: EvalCase, hits: list[dict]) -> bool:
    expect = _split_keywords(case.expect_keywords)
    if not expect:
        return len(hits) > 0
    for hit in hits:
        haystack = f"{hit.get('source_name') or ''} {hit.get('doc_code') or ''} {hit.get('content') or ''}"
        if any(keyword in haystack for keyword in expect):
            return True
    return False


MODE_BM25_WEIGHT = {"vector": 0.0, "keyword": 1.0}  # hybrid → None（默认融合权重）


def run_eval(
    db: Session,
    cases: list[EvalCase],
    k: int = 5,
    with_answer: bool = False,
    run_name: str | None = None,
    actor_id: int | None = None,
    mode: str = "hybrid",
    on_progress: Callable[[dict], None] | None = None,
) -> EvalRun:
    """逐用例评估：检索命中 +（可选）离线问答引用支撑。不调用在线大模型规划，耗时可控。

    mode 决定检索模式（与检索测试页一致）：hybrid 融合 / vector 语义 / keyword 关键词；
    该模式同时作用于命中判定与离线问答的引用构建，保证两种判定使用同一份召回结果。
    勾选 with_answer 时会调用已配置的生成模型逐题作答，但不写入问答历史。
    """
    started = datetime.now()
    run_no = f"ER{started:%Y%m%d%H%M%S}{db.query(EvalRun).count() % 100:02d}"
    run = EvalRun(
        run_no=run_no,
        run_name=(run_name or "").strip()[:100] or None,
        k=k,
        with_answer=1 if with_answer else 0,
        mode=mode if mode in MODE_BM25_WEIGHT or mode == "hybrid" else "hybrid",
        total=len(cases),
        status=9,
        actor_id=actor_id,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    bm25_weight = MODE_BM25_WEIGHT.get(mode)

    results: list[dict] = []
    passed = 0
    hit_count = 0
    grounded_count = 0
    t0 = time.perf_counter()
    try:
        # 含问答时，逐题串行等模型是主要耗时。先并发取回所有回答，再串行做判定与落库。
        # 每个线程使用独立 Session，避免多线程共用主线程的 Session。
        answers: list[dict | None] = [None] * len(cases)
        if with_answer:
            def _answer_one(index: int, question: str) -> tuple[int, dict]:
                session = SessionLocal()
                try:
                    return index, knowledge.answer_question(
                        session, question, k, bm25_weight=bm25_weight
                    )
                finally:
                    session.close()

            # 并发度取题目数（上限 16）：实测 13 题 4 并发约 30s、8 并发约 17s、
            # 13 并发约 12s，DashScope 兼容接口均未出现限流。
            with ThreadPoolExecutor(max_workers=min(16, len(cases) or 1)) as pool:
                futures = [
                    pool.submit(_answer_one, index, case.question)
                    for index, case in enumerate(cases)
                ]
                done = 0
                for future in as_completed(futures):
                    index, result = future.result()
                    answers[index] = result
                    done += 1
                    if on_progress:
                        on_progress(
                            {
                                "done": done,
                                "total": len(cases),
                                "question": cases[index].question,
                                "hit": None,
                                "grounded": None,
                                "passed_count": 0,
                                "elapsed_ms": int((time.perf_counter() - t0) * 1000),
                            }
                        )

        for index, case in enumerate(cases):
            case_t0 = time.perf_counter()
            hits = knowledge.search(db, case.question, k, bm25_weight=bm25_weight)
            hit_ok = _case_hit_ok(case, hits)
            hit_count += 1 if hit_ok else 0

            expect = _split_keywords(case.expect_keywords)
            # 资料外口径：最低来源要求为 0 表示应拒答（与 seed_demo_cases 一致）
            is_oos = case.min_sources == 0
            top1_score = hits[0].get("score") if hits else None
            top_scores = [
                {"source": hit["source_name"], "score": hit["score"]} for hit in hits[:3]
            ]

            # 离线问答结果：规则判定与详情共用同一份数据
            citations: list[dict] = []
            full_answer = ""
            refused: bool | None = None
            answer_mode: str | None = None
            grounded: bool | None = None
            oos_ok: bool | None = None
            n_cites = 0
            if with_answer:
                res = answers[index] or {}
                citations = res.get("citations") or []
                full_answer = res.get("answer") or ""
                refused = bool(res.get("refused"))
                answer_mode = res.get("mode")
                n_cites = len(citations)
                if refused:
                    grounded = case.min_sources == 0
                else:
                    grounded = n_cites >= case.min_sources
                grounded_count += 1 if grounded else 0
                # 资料外诚实处理：应拒答且未伪造引用
                if is_oos:
                    oos_ok = bool(refused and n_cites == 0)
                ok = hit_ok and grounded
            else:
                ok = hit_ok

            # 11 条机器规则（编号 / 名称与智矿云一致，判定按甘谷云路字段适配）
            rules = _eval_rules(
                is_oos=is_oos,
                with_answer=with_answer,
                hit=hit_ok,
                grounded=grounded,
                oos_ok=oos_ok,
                refused=refused,
                n_cites=n_cites,
                answer=full_answer,
                top1_score=top1_score,
                top_scores=top_scores,
                citations=citations,
                expect_keywords=expect,
                mode=answer_mode,
            )

            detail: dict = {
                "case_no": case.case_no,
                "question": case.question,
                "expect_keywords": expect,
                "hit": hit_ok,
                "rules": rules,
                "top1": hits[0]["source_name"] if hits else None,
                "top_scores": top_scores,
                # 以下为新增字段（规则判定输入）；原有 hit / grounded / top1 等字段语义不变
                "top1_score": top1_score,
                "oos_ok": oos_ok,
                "refused": refused,
                "n_cites": n_cites,
                "grounded": grounded,
            }

            if with_answer:
                detail.update(
                    {
                        "citation_count": n_cites,
                        "citations": [c.get("source") for c in citations][:5],
                        "mode": answer_mode,
                        "answer": full_answer[:300],
                    }
                )

            detail["passed"] = ok
            detail["latency_ms"] = int((time.perf_counter() - case_t0) * 1000)
            passed += 1 if ok else 0
            results.append(detail)

            # 实时进度回调：供异步任务轮询展示（含问答时单题耗时较长）
            if on_progress:
                on_progress(
                    {
                        "done": len(results),
                        "total": len(cases),
                        "question": case.question,
                        "hit": hit_ok,
                        "grounded": detail.get("grounded"),
                        "passed": ok,
                        "passed_count": passed,
                        "elapsed_ms": int((time.perf_counter() - t0) * 1000),
                    }
                )

        run.passed = passed
        run.hit_count = hit_count
        run.grounded_count = grounded_count
        run.status = 0
        run.duration_ms = int((time.perf_counter() - t0) * 1000)
        run.detail = results
        db.commit()
        db.refresh(run)

        # 11 条机器规则汇总（瞬态属性，不落库）：detail 已逐题带上 rules；
        # 异步任务 result 直接取这里的 summary / rows，保证三处接口口径一致。
        rules_summary, machine_pass_rate = aggregate_rules(results)
        run.summary = {
            "total": len(cases),
            "passed": passed,
            "hit_count": hit_count,
            "grounded_count": grounded_count,
            "rules_summary": rules_summary,
            "machine_pass_rate": machine_pass_rate,
            "mode": run.mode,
            "k": run.k,
            "with_answer": with_answer,
            "run_name": run.run_name,
            "duration_ms": run.duration_ms,
        }
        run.rows = results
        return run
    except Exception:
        db.rollback()
        run.status = 1
        db.commit()
        raise


# ---------------- 异步评估任务（进度可轮询） ----------------
# 含问答的评估逐题调用大模型，整体可能持续数分钟；改为后台线程执行 + 内存进度表，
# 前端轮询即可看到「第几题 / 共几题 / 当前题目 / 已通过」，避免单个长请求超时。

EVAL_JOBS: dict[str, dict] = {}
_JOBS_LOCK = threading.Lock()
_JOB_KEEP = 30  # 仅保留最近 30 个任务，防止长时间运行内存堆积


def _job_update(job_id: str, patch: dict) -> None:
    with _JOBS_LOCK:
        job = EVAL_JOBS.get(job_id)
        if job is not None:
            job.update(patch)


def get_eval_job(job_id: str) -> dict | None:
    with _JOBS_LOCK:
        job = EVAL_JOBS.get(job_id)
        return dict(job) if job else None


def start_eval_job(
    case_ids: list[int],
    k: int = 5,
    with_answer: bool = False,
    run_name: str | None = None,
    actor_id: int | None = None,
    mode: str = "hybrid",
) -> dict:
    """启动后台评估线程，立即返回任务快照（status=running）。"""
    job_id = uuid.uuid4().hex[:12]
    snapshot = {
        "job_id": job_id,
        "status": "running",
        "done": 0,
        "total": len(case_ids),
        "question": "",
        "passed_count": 0,
        "elapsed_ms": 0,
        "result": None,
        "error": None,
        "started_at": time.time(),
    }
    with _JOBS_LOCK:
        EVAL_JOBS[job_id] = snapshot
        if len(EVAL_JOBS) > _JOB_KEEP:
            for old in sorted(EVAL_JOBS, key=lambda j: EVAL_JOBS[j]["started_at"])[: len(EVAL_JOBS) - _JOB_KEEP]:
                EVAL_JOBS.pop(old, None)
    threading.Thread(
        target=_run_eval_job,
        args=(job_id, case_ids, k, with_answer, run_name, actor_id, mode),
        daemon=True,
        name=f"eval-job-{job_id}",
    ).start()
    return dict(snapshot)


def _run_eval_job(
    job_id: str,
    case_ids: list[int],
    k: int,
    with_answer: bool,
    run_name: str | None,
    actor_id: int | None,
    mode: str,
) -> None:
    db = SessionLocal()
    try:
        cases = list(
            db.scalars(
                select(EvalCase)
                .where(EvalCase.id.in_(case_ids), EvalCase.is_deleted == 0)
                .order_by(EvalCase.id)
            )
        )
        run = run_eval(
            db,
            cases,
            k=k,
            with_answer=with_answer,
            run_name=run_name,
            actor_id=actor_id,
            mode=mode,
            on_progress=lambda p: _job_update(job_id, p),
        )
        _job_update(
            job_id,
            {
                "status": "done",
                "done": run.total,
                "passed_count": run.passed or 0,
                "result": {
                    "run_no": run.run_no,
                    "id": run.id,
                    "total": run.total,
                    "passed": run.passed,
                    "hit_count": run.hit_count,
                    "grounded_count": run.grounded_count,
                    "duration_ms": run.duration_ms,
                    # 新增：规则矩阵 / 逐题结果 / 规则元信息，供前端汇总面板、报告导出与 A/B 对比
                    "mode": run.mode,
                    "k": run.k,
                    "with_answer": bool(run.with_answer),
                    "run_name": run.run_name,
                    "created_at": run.created_at.isoformat() if run.created_at else None,
                    "summary": getattr(run, "summary", None) or {},
                    "rows": getattr(run, "rows", None) or (run.detail or []),
                    "rule_meta": rule_meta(),
                },
            },
        )
    except Exception as exc:  # 任务失败也要让前端拿到原因
        _job_update(job_id, {"status": "error", "error": str(exc) or "评估失败"})
    finally:
        db.close()


def seed_demo_cases(db: Session) -> list[EvalCase]:
    """导入示例用例（幂等：按问题去重）。覆盖资料内主干问题 + 资料外拒答校验。"""
    samples = [
        # —— 资料内：路面 ——
        {"question": "沥青路面坑槽修补有哪些要求？", "expect_keywords": "坑槽", "min_sources": 1},
        {"question": "路面裂缝如何评定与处理？", "expect_keywords": "裂缝", "min_sources": 1},
        {"question": "路面车辙的评定标准是什么？", "expect_keywords": "车辙", "min_sources": 1},
        {"question": "路面平整度用什么指标衡量？", "expect_keywords": "平整度", "min_sources": 1},
        {"question": "路面损坏状况指数 PCI 如何计算与分级？", "expect_keywords": "PCI", "min_sources": 1},
        {"question": "沥青路面出现松散、泛油应如何处治？", "expect_keywords": "松散", "min_sources": 1},
        # —— 资料内：桥隧与设施 ——
        {"question": "桥梁经常检查包括哪些内容？", "expect_keywords": "经常检查", "min_sources": 1},
        {"question": "隧道土建结构的养护检查分为哪几类？", "expect_keywords": "检查", "min_sources": 1},
        {"question": "公路养护作业区的安全布置有什么要求？", "expect_keywords": "作业", "min_sources": 1},
        # —— 资料内：业务流程 ——
        {"question": "巡查发现的问题如何闭环处理？", "expect_keywords": "", "min_sources": 1,
         "remark": "结合巡查/工单流程作答"},
        # —— 资料外：应拒答 ——
        {"question": "如何办理不动产登记抵押手续？", "expect_keywords": "", "min_sources": 0,
         "remark": "资料外问题，应拒答"},
        {"question": "公司今年的股票行情怎么样？", "expect_keywords": "", "min_sources": 0,
         "remark": "资料外问题，应拒答"},
    ]
    created: list[EvalCase] = []
    for item in samples:
        exists = db.scalar(select(EvalCase).where(EvalCase.question == item["question"], EvalCase.is_deleted == 0))
        if exists:
            continue
        row = EvalCase(
            case_no=f"EC{datetime.now():%Y%m%d%H%M%S}{len(created):02d}",
            question=item["question"],
            expect_keywords=item.get("expect_keywords"),
            min_sources=item.get("min_sources", 1),
            remark=item.get("remark"),
        )
        db.add(row)
        created.append(row)
    if created:
        db.commit()
    return created
