"""知识库（RAG）：资料上传、分块、检索、问答、索引同步。"""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import get_current_user, require_roles
from app.core.errors import BizError
from app.models.entities import KnowledgeChunk, KnowledgeDoc, KnowledgeFile, User
from app.schemas import (
    ChunkOut,
    KnowledgeFileOut,
    KnowledgeSearchRequest,
    RAGAskRequest,
    SearchHit,
)
from app.services import knowledge, llm

router = APIRouter(prefix="/knowledge", tags=["知识库 / RAG"])


@router.get("/model-health", summary="RAG 链路自检（默认服务商优先，回落 Ollama）")
def model_health(
    deep: bool = Query(True, description="是否执行轻量补全测试"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """只检查 RAG 生成链路，不受 Agent 配置影响。

    配置来源与 ask 同源（默认服务商优先，未配置才回落 .env 的 RAG 链路）；异常以 status 返回，不抛错。
    """
    from app.services import platform as platform_service

    cfg = platform_service.resolve_llm(db, "rag")
    row = platform_service.get_default_provider(db)
    info = llm.health_check(cfg, deep=deep)
    return {
        "code": 0,
        "message": "ok",
        "data": {
            **info,
            "label": "rag",
            "source": "database" if row else "env",
            "provider_name": row.name if row else None,
        },
    }


@router.post("/search", summary="条文与资料混合检索（BM25 + 向量）")
def search(
    payload: KnowledgeSearchRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("technician", "approver", "admin", "viewer")),
):
    hits = knowledge.search(db, payload.query, payload.top_k, payload.distress_type, payload.bm25_weight)
    bm25_weight, vector_weight = knowledge.resolve_weights(payload.bm25_weight)
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "query": payload.query,
            "top_k": payload.top_k,
            "count": len(hits),
            "min_score": settings.rag_min_score,
            "hits": hits,
            "weights": {"bm25": bm25_weight, "vector": vector_weight},
            "retrieval": {
                "method": f"hybrid(bm25 {bm25_weight} + vector {vector_weight})",
                "embedding": settings.embedding_provider,
                "dim": settings.embedding_dim,
                "min_score": settings.rag_min_score,
                "query_expansion": knowledge.rewrite_query(payload.query),
            },
        },
    }


@router.post("/ask", summary="RAG 问答（带引用；未配置模型时抽取式回答）")
def ask(
    payload: RAGAskRequest,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("technician", "approver", "admin", "viewer")),
):
    result = knowledge.answer_question(db, payload.question, payload.top_k)
    return {"code": 0, "message": "ok", "data": {"question": payload.question, **result}}


@router.get("/files", summary="资料列表")
def list_files(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(KnowledgeFile).where(KnowledgeFile.is_deleted == 0)
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    rows = list(db.scalars(stmt.order_by(KnowledgeFile.id.desc()).offset((page - 1) * page_size).limit(page_size)))
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "total": total,
            "page": page,
            "page_size": page_size,
            "list": [KnowledgeFileOut.model_validate(row).model_dump() for row in rows],
            "supported_types": sorted(knowledge.SUPPORTED_TYPES),
            "max_mb": settings.rag_max_file_mb,
            "chunk_size": settings.rag_chunk_size,
            "chunk_overlap": settings.rag_chunk_overlap,
        },
    }


@router.post("/files", summary="上传资料并分块入库（txt/md/pdf/docx）")
async def upload_file(
    file: UploadFile = File(...),
    doc_code: str | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
):
    filename = file.filename or ""
    if not filename:
        raise BizError(4000, "缺少文件名", 400)
    data = await file.read()
    try:
        row = knowledge.create_file(db, filename, data, user.id, doc_code)
    except BizError:
        raise
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        raise BizError(5000, f"资料入库失败：{exc}", 500) from exc
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "file": KnowledgeFileOut.model_validate(row).model_dump(),
            "chunk_preview": [
                {
                    "chunk_no": chunk.chunk_no,
                    "chunk_index": chunk.chunk_index,
                    "content": chunk.content[:200],
                    "page_no": chunk.page_no,
                    "embedding_dim": len(chunk.embedding or []),
                }
                for chunk in db.scalars(
                    select(KnowledgeChunk)
                    .where(KnowledgeChunk.file_id == row.id)
                    .order_by(KnowledgeChunk.chunk_index)
                    .limit(3)
                )
            ],
        },
    }


@router.put("/files/{file_no}", summary="更新资料内容并重建索引（旧分块失效）")
async def update_file(
    file_no: str,
    file: UploadFile = File(...),
    doc_code: str | None = Form(None),
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
):
    row = db.scalar(
        select(KnowledgeFile).where(KnowledgeFile.file_no == file_no, KnowledgeFile.is_deleted == 0)
    )
    if not row:
        raise BizError(4004, "资料不存在", 404)
    filename = file.filename or ""
    if not filename:
        raise BizError(4000, "缺少文件名", 400)
    data = await file.read()
    old_chunks = row.chunk_count
    try:
        updated = knowledge.update_file(db, row, filename, data, doc_code)
    except BizError:
        raise
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        raise BizError(5000, f"资料更新失败：{exc}", 500) from exc
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "file": KnowledgeFileOut.model_validate(updated).model_dump(),
            "old_chunks": old_chunks,
            "new_chunks": updated.chunk_count,
        },
    }


@router.get("/files/{file_no}/chunks", summary="查看分块与向量元数据")
def file_chunks(
    file_no: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    row = db.scalar(select(KnowledgeFile).where(KnowledgeFile.file_no == file_no, KnowledgeFile.is_deleted == 0))
    if not row:
        raise BizError(4004, "资料不存在", 404)
    stmt = select(KnowledgeChunk).where(KnowledgeChunk.file_id == row.id, KnowledgeChunk.is_deleted == 0)
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    chunks = list(
        db.scalars(stmt.order_by(KnowledgeChunk.chunk_index).offset((page - 1) * page_size).limit(page_size))
    )
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "file": KnowledgeFileOut.model_validate(row).model_dump(),
            "total": total,
            "page": page,
            "page_size": page_size,
            "list": [
                ChunkOut(
                    chunk_no=chunk.chunk_no,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    source_name=chunk.source_name,
                    doc_code=chunk.doc_code,
                    clause_no=chunk.clause_no,
                    page_no=chunk.page_no,
                    char_start=chunk.char_start,
                    char_end=chunk.char_end,
                    embedding_dim=len(chunk.embedding or []),
                    tokens_count=len(chunk.tokens or []),
                ).model_dump()
                for chunk in chunks
            ],
        },
    }


@router.post("/files/{file_no}/reindex", summary="重建索引（同步更新）")
def reindex_file(
    file_no: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
):
    row = db.scalar(select(KnowledgeFile).where(KnowledgeFile.file_no == file_no, KnowledgeFile.is_deleted == 0))
    if not row:
        raise BizError(4004, "资料不存在", 404)
    refreshed = knowledge.reindex_file(db, row)
    return {"code": 0, "message": "ok", "data": KnowledgeFileOut.model_validate(refreshed).model_dump()}


@router.delete("/files/{file_no}", summary="删除资料并同步移除索引")
def delete_file(
    file_no: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("admin")),
):
    row = db.scalar(select(KnowledgeFile).where(KnowledgeFile.file_no == file_no, KnowledgeFile.is_deleted == 0))
    if not row:
        raise BizError(4004, "资料不存在", 404)
    knowledge.delete_file(db, row)
    return {"code": 0, "message": "ok", "data": {"file_no": file_no, "deleted_chunks": True}}


@router.get("/clauses", summary="内置规范条文列表")
def clauses(
    distress_type: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    stmt = select(KnowledgeDoc).where(KnowledgeDoc.is_deleted == 0)
    if distress_type:
        stmt = stmt.where(KnowledgeDoc.distress_types.like(f"%{distress_type}%"))
    rows = list(db.scalars(stmt.order_by(KnowledgeDoc.doc_code, KnowledgeDoc.clause_no)))
    return {
        "code": 0,
        "message": "ok",
        "data": [
            {
                "id": row.id,
                "doc_code": row.doc_code,
                "clause_no": row.clause_no,
                "title": row.title,
                "content": row.content,
                "distress_types": row.distress_types,
                "effective_date": row.effective_date.isoformat() if row.effective_date else None,
                "version": row.version,
            }
            for row in rows
        ],
    }


@router.get("/stats", summary="知识库统计")
def stats(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return {
        "code": 0,
        "message": "ok",
        "data": {
            "files": int(db.scalar(select(func.count()).select_from(KnowledgeFile).where(KnowledgeFile.is_deleted == 0)) or 0),
            "chunks": knowledge.count_chunks(db),
            # docs = 规范部数（按 doc_code 去重），clauses = 条文条数；两者不能混为一谈
            "docs": int(db.scalar(
                select(func.count(func.distinct(KnowledgeDoc.doc_code))).where(KnowledgeDoc.is_deleted == 0)
            ) or 0),
            "clauses": int(db.scalar(select(func.count()).select_from(KnowledgeDoc).where(KnowledgeDoc.is_deleted == 0)) or 0),
            "embedding": settings.embedding_provider,
            "dim": settings.embedding_dim,
            "llm_enabled": settings.rag_llm.enabled,
            "llm_model": settings.rag_llm.model or None,
            "llm_provider": llm.provider(settings.rag_llm),
        },
    }


@router.get("/eval", summary="固定评估问题集结果")
def eval_result(user: User = Depends(get_current_user)):
    # 评测资产随仓库分发（顶层 eval/），与运行时 data_dir 无关
    path = settings.eval_dir / "rag" / "report.json"
    if not path.exists():
        return {"code": 0, "message": "ok", "data": {"available": False, "note": "尚未运行 scripts/quality/rag_eval.py"}}
    return {"code": 0, "message": "ok", "data": {"available": True, **json.loads(path.read_text("utf-8"))}}
