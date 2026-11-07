"""智能体平台支撑服务：模型服务商 / 编排配置 / 问答评估。

职责：
- 模型服务商（t_model_provider）：密钥混淆存取、供应商预置、默认服务商解析；
  解析出的 LLMConfig 供 RAG 问答与 Agent 规划链路使用（未配置时回落到环境变量链路）。
- 编排配置（t_orchestration_config）：单行配置，问答链路实时读取（提示词 / 温度 / K / 检索开关）。
- 问答评估（t_eval_case / t_eval_run）：固定用例逐题判定检索命中与引用支撑，全部本地执行。
"""
from __future__ import annotations

import base64
import threading
import time
import uuid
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
DEFAULT_SYSTEM_PROMPT = ""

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
    db.commit()
    db.refresh(row)
    return row


# ---------------- 问答评估 ----------------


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

    mode 决定检索模式（与检索测试页一致）：hybrid 融合 / vector 语义 / keyword 关键词。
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
        for case in cases:
            case_t0 = time.perf_counter()
            hits = knowledge.search(db, case.question, k, bm25_weight=bm25_weight)
            hit_ok = _case_hit_ok(case, hits)
            hit_count += 1 if hit_ok else 0

            # 机器规则逐条判定，便于详情里看清“过了哪条、挂在哪条”
            expect = _split_keywords(case.expect_keywords)
            rules = [{"name": "检索命中", "ok": len(hits) > 0}]
            if expect:
                rules.append({"name": "预期关键词", "ok": hit_ok})

            detail: dict = {
                "case_no": case.case_no,
                "question": case.question,
                "expect_keywords": expect,
                "hit": hit_ok,
                "rules": rules,
                "top1": hits[0]["source_name"] if hits else None,
                "top_scores": [
                    {"source": hit["source_name"], "score": hit["score"]} for hit in hits[:3]
                ],
            }

            if with_answer:
                res = knowledge.answer_question(db, case.question, k)
                citations = res.get("citations") or []
                if res.get("refused"):
                    grounded = case.min_sources == 0
                else:
                    grounded = len(citations) >= case.min_sources
                grounded_count += 1 if grounded else 0
                ok = hit_ok and grounded
                if case.min_sources == 0:
                    rules.append({"name": "资料外拒答", "ok": bool(res.get("refused"))})
                else:
                    rules.append({"name": f"引用≥{case.min_sources}条", "ok": grounded})
                detail.update(
                    {
                        "grounded": grounded,
                        "citation_count": len(citations),
                        "citations": [c.get("source") for c in citations][:5],
                        "mode": res.get("mode"),
                        "answer": (res.get("answer") or "")[:300],
                    }
                )
            else:
                grounded = None
                ok = hit_ok
                detail["grounded"] = None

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
