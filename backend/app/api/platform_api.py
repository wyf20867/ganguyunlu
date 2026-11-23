"""智能体平台接口：模型服务管理 / 智能体编排 / 问答评估。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import get_current_user, require_roles
from app.core.errors import BizError
from app.models.entities import EvalCase, EvalRun, ModelProvider, User
from app.schemas import EvalCaseRequest, EvalRunRequest, ModelProviderRequest, OrchestrationRequest
from app.services import llm, platform

router = APIRouter(tags=["智能体平台"])


def _provider_out(row: ModelProvider) -> dict:
    return {
        "id": row.id,
        "name": row.name,
        "vendor": row.vendor,
        "model": row.model,
        "base_url": row.base_url,
        "key_saved": bool(row.api_key),
        "is_default": bool(row.is_default),
        "enabled": bool(row.enabled),
        "remark": row.remark,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


# ---------------- 模型服务管理 ----------------


@router.get("/models/presets", summary="服务商预置信息")
def presets(user: User = Depends(get_current_user)):
    return {"code": 0, "message": "ok", "data": {"list": platform.provider_presets()}}


@router.get("/models/providers", summary="已配置模型服务列表")
def list_providers(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = list(
        db.scalars(
            select(ModelProvider)
            .where(ModelProvider.is_deleted == 0)
            .order_by(ModelProvider.is_default.desc(), ModelProvider.id)
        )
    )
    default = platform.get_default_provider(db)
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "list": [_provider_out(row) for row in rows],
            "default_model": f"{default.name} · {default.model}" if default else None,
            "max_mb": settings.rag_max_file_mb,
        },
    }


@router.post("/models/providers", summary="新增模型服务")
def create_provider(
    payload: ModelProviderRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
):
    if not payload.api_key.strip():
        raise BizError(4000, "请填写 API Key", 400)
    row = ModelProvider(
        name=payload.name.strip(),
        vendor=payload.vendor,
        model=payload.model.strip(),
        base_url=payload.base_url.strip(),
        api_key=platform.mask_key(payload.api_key.strip()),
        enabled=1 if payload.enabled else 0,
    )
    if payload.is_default:
        platform.clear_default(db)
        row.is_default = 1
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"code": 0, "message": "ok", "data": _provider_out(row)}


def _load_provider(db: Session, provider_id: int) -> ModelProvider:
    row = db.scalar(select(ModelProvider).where(ModelProvider.id == provider_id, ModelProvider.is_deleted == 0))
    if not row:
        raise BizError(4004, "模型服务不存在", 404)
    return row


@router.put("/models/providers/{provider_id}", summary="编辑模型服务")
def update_provider(
    provider_id: int,
    payload: ModelProviderRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
):
    row = _load_provider(db, provider_id)
    row.name = payload.name.strip()
    row.vendor = payload.vendor
    row.model = payload.model.strip()
    row.base_url = payload.base_url.strip()
    if payload.api_key.strip():
        row.api_key = platform.mask_key(payload.api_key.strip())
    row.enabled = 1 if payload.enabled else 0
    if payload.is_default and not row.is_default:
        platform.clear_default(db, keep_id=row.id)
        row.is_default = 1
    elif not payload.is_default and row.is_default:
        row.is_default = 0
    db.commit()
    db.refresh(row)
    return {"code": 0, "message": "ok", "data": _provider_out(row)}


@router.delete("/models/providers/{provider_id}", summary="删除模型服务")
def delete_provider(
    provider_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
):
    row = _load_provider(db, provider_id)
    row.is_deleted = 1
    row.is_default = 0
    db.commit()
    return {"code": 0, "message": "ok", "data": {"id": provider_id}}


@router.post("/models/providers/{provider_id}/default", summary="设为问答默认服务商")
def set_default(
    provider_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
):
    row = _load_provider(db, provider_id)
    if not row.enabled:
        raise BizError(4000, "该服务未启用，不能设为默认", 400)
    platform.clear_default(db, keep_id=row.id)
    row.is_default = 1
    db.commit()
    return {"code": 0, "message": f"已将 {row.name} · {row.model} 设为问答默认服务商", "data": _provider_out(row)}


@router.post("/models/providers/{provider_id}/test", summary="测试连通性（探活 + 轻量补全）")
def test_provider(
    provider_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = _load_provider(db, provider_id)
    from app.core.config import LLMConfig

    cfg = LLMConfig(
        label=f"provider-{row.id}",
        provider="openai_compatible",
        base_url=row.base_url,
        model=row.model,
        api_key=platform.unmask_key(row.api_key),
        timeout=settings.agent_llm_timeout,
    )
    info = llm.health_check(cfg, deep=True)
    return {
        "code": 0 if info.get("status") == "ok" else 1,
        "message": info.get("message") or info.get("status"),
        "data": info,
    }


# ---------------- 智能体编排 ----------------


@router.get("/orchestration", summary="读取编排配置")
def get_orchestration(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = platform.get_orchestration(db)
    data = {
        "agent_name": row.agent_name if row else platform.DEFAULT_AGENT_NAME,
        "system_prompt": (row.system_prompt if row and row.system_prompt else platform.DEFAULT_SYSTEM_PROMPT),
        "temperature": float(row.temperature) if row else 0.3,
        "retrieval_enabled": bool(row.retrieval_enabled) if row else True,
        "top_k": row.top_k if row else 3,
        "graph": platform.graph_from_row(row),
        "updated_at": row.updated_at.isoformat() if row and row.updated_at else None,
    }
    return {"code": 0, "message": "ok", "data": data}


@router.put("/orchestration", summary="保存编排配置（对问答链路即时生效）")
def save_orchestration(
    payload: OrchestrationRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
):
    row = platform.save_orchestration(
        db,
        {
            "agent_name": payload.agent_name,
            "system_prompt": payload.system_prompt,
            "temperature": payload.temperature,
            "retrieval_enabled": payload.retrieval_enabled,
            "top_k": payload.top_k,
            "graph": payload.graph,
        },
    )
    return {"code": 0, "message": "编排配置已保存，对在线问答与智能体即时生效", "data": {"updated_at": row.updated_at.isoformat() if row.updated_at else None}}


# ---------------- 问答评估 ----------------


def _case_out(row: EvalCase) -> dict:
    return {
        "id": row.id,
        "case_no": row.case_no,
        "question": row.question,
        "expect_keywords": row.expect_keywords or "",
        "min_sources": row.min_sources,
        "enabled": bool(row.enabled),
        "remark": row.remark,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


@router.get("/rag-eval/cases", summary="评估用例列表")
def list_cases(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = list(db.scalars(select(EvalCase).where(EvalCase.is_deleted == 0).order_by(EvalCase.id)))
    return {"code": 0, "message": "ok", "data": {"list": [_case_out(row) for row in rows]}}


@router.post("/rag-eval/cases", summary="新增评估用例")
def create_case(
    payload: EvalCaseRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    seq = int(db.scalar(select(func.count()).select_from(EvalCase)) or 0)
    row = EvalCase(
        case_no=f"EC{seq + 1:03d}",
        question=payload.question.strip(),
        expect_keywords=(payload.expect_keywords or "").strip() or None,
        min_sources=payload.min_sources,
        enabled=1 if payload.enabled else 0,
        remark=payload.remark,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return {"code": 0, "message": "ok", "data": _case_out(row)}


@router.put("/rag-eval/cases/{case_id}", summary="编辑评估用例")
def update_case(
    case_id: int,
    payload: EvalCaseRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.scalar(select(EvalCase).where(EvalCase.id == case_id, EvalCase.is_deleted == 0))
    if not row:
        raise BizError(4004, "评估用例不存在", 404)
    row.question = payload.question.strip()
    row.expect_keywords = (payload.expect_keywords or "").strip() or None
    row.min_sources = payload.min_sources
    row.enabled = 1 if payload.enabled else 0
    row.remark = payload.remark
    db.commit()
    db.refresh(row)
    return {"code": 0, "message": "ok", "data": _case_out(row)}


@router.delete("/rag-eval/cases/{case_id}", summary="删除评估用例")
def delete_case(
    case_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.scalar(select(EvalCase).where(EvalCase.id == case_id, EvalCase.is_deleted == 0))
    if not row:
        raise BizError(4004, "评估用例不存在", 404)
    row.is_deleted = 1
    db.commit()
    return {"code": 0, "message": "ok", "data": {"id": case_id}}


@router.post("/rag-eval/seed", summary="导入示例用例（幂等）")
def seed_cases(db: Session = Depends(get_db), user: User = Depends(require_roles("admin", "technician", "approver"))):
    created = platform.seed_demo_cases(db)
    return {"code": 0, "message": f"已导入 {len(created)} 条示例用例", "data": {"count": len(created)}}


def _resolve_eval_request(db: Session, payload: EvalRunRequest):
    """解析评估参数与用例集（同步运行与异步任务共用）。"""
    mode = payload.mode if payload.mode in ("hybrid", "vector", "keyword") else "hybrid"
    k, with_answer, run_name = payload.k, payload.with_answer, payload.run_name
    if payload.rerun_of:
        prev = db.scalar(select(EvalRun).where(EvalRun.run_no == payload.rerun_of))
        if not prev:
            raise BizError(4004, "要重跑的运行记录不存在", 404)
        # 重跑沿用原运行的参数（k / 含问答 / 检索模式），用例取当前启用集
        k, with_answer = prev.k, bool(prev.with_answer)
        mode = prev.mode if prev.mode in ("hybrid", "vector", "keyword") else mode
        run_name = f"重跑#{prev.id}"
    stmt = select(EvalCase).where(EvalCase.is_deleted == 0, EvalCase.enabled == 1).order_by(EvalCase.id)
    if payload.case_ids:
        stmt = stmt.where(EvalCase.id.in_(payload.case_ids))
    cases = list(db.scalars(stmt))
    if not cases:
        raise BizError(4000, "没有可运行的启用用例", 400)
    return cases, k, with_answer, run_name, mode


@router.post("/rag-eval/run", summary="运行评估（选中或全部启用用例）")
def run_cases(
    payload: EvalRunRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cases, k, with_answer, run_name, mode = _resolve_eval_request(db, payload)
    run = platform.run_eval(
        db,
        cases,
        k=k,
        with_answer=with_answer,
        run_name=run_name,
        actor_id=user.id,
        mode=mode,
    )
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "run_no": run.run_no,
            "total": run.total,
            "passed": run.passed,
            "hit_count": run.hit_count,
            "grounded_count": run.grounded_count,
            "duration_ms": run.duration_ms,
            "detail": run.detail or [],
        },
    }


@router.post("/rag-eval/run/jobs", summary="异步运行评估（含问答时用于展示进度）")
def start_run_job(
    payload: EvalRunRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    cases, k, with_answer, run_name, mode = _resolve_eval_request(db, payload)
    job = platform.start_eval_job(
        [c.id for c in cases],
        k=k,
        with_answer=with_answer,
        run_name=run_name,
        actor_id=user.id,
        mode=mode,
    )
    return {"code": 0, "message": "ok", "data": job}


@router.get("/rag-eval/run/jobs/{job_id}", summary="评估任务进度")
def get_run_job(job_id: str, user: User = Depends(get_current_user)):
    job = platform.get_eval_job(job_id)
    if not job:
        raise BizError(4004, "评估任务不存在或已过期", 404)
    return {"code": 0, "message": "ok", "data": job}


@router.get("/rag-eval/runs", summary="评估运行记录")
def list_runs(
    page: int = 1,
    page_size: int = 10,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(EvalRun)
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    rows = list(db.scalars(stmt.order_by(EvalRun.id.desc()).offset((page - 1) * page_size).limit(page_size)))
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "total": total,
            "page": page,
            "page_size": page_size,
            "list": [
                {
                    "id": row.id,
                    "run_no": row.run_no,
                    "run_name": row.run_name,
                    "k": row.k,
                    "with_answer": bool(row.with_answer),
                    "mode": row.mode or "hybrid",
                    "review": row.review or 0,
                    "total": row.total,
                    "passed": row.passed,
                    "hit_count": row.hit_count,
                    "grounded_count": row.grounded_count,
                    "status": row.status,
                    "duration_ms": row.duration_ms,
                    "created_at": row.created_at.isoformat() if row.created_at else None,
                }
                for row in rows
            ],
        },
    }


@router.put("/rag-eval/runs/{run_no}/review", summary="人工评价：0 未评 / 1 认可 / 2 需改进")
def review_run(
    run_no: str,
    payload: dict,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.scalar(select(EvalRun).where(EvalRun.run_no == run_no))
    if not row:
        raise BizError(4004, "运行记录不存在", 404)
    value = int(payload.get("review") or 0)
    if value not in (0, 1, 2):
        raise BizError(4000, "review 取值须为 0/1/2", 400)
    row.review = value
    db.commit()
    return {"code": 0, "message": "ok", "data": {"run_no": run_no, "review": value}}


@router.get("/rag-eval/runs/{run_no}", summary="评估运行详情（逐用例结果）")
def run_detail(run_no: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.scalar(select(EvalRun).where(EvalRun.run_no == run_no))
    if not row:
        raise BizError(4004, "运行记录不存在", 404)
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "run_no": row.run_no,
            "run_name": row.run_name,
            "k": row.k,
            "with_answer": bool(row.with_answer),
            "mode": row.mode or "hybrid",
            "review": row.review or 0,
            "total": row.total,
            "passed": row.passed,
            "hit_count": row.hit_count,
            "grounded_count": row.grounded_count,
            "status": row.status,
            "duration_ms": row.duration_ms,
            "detail": row.detail or [],
        },
    }
