"""知识库、检索与养护建议相关的请求/响应模型。"""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.base import ORMModel


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    top_k: int = Field(5, ge=1, le=20)
    distress_type: str | None = None
    bm25_weight: float | None = Field(None, ge=0, le=1, description="关键词(BM25)权重，向量权重为 1-x；不传用服务端默认")


class RAGAskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    top_k: int | None = Field(None, ge=1, le=10, description="不传时使用智能体编排配置的召回条数")


class PlanSuggestRequest(BaseModel):
    route_code: str = Field(..., min_length=3, max_length=10)
    plan_month: str = Field(..., pattern=r"^\d{4}-\d{2}$")
    element_ids: list[str] | None = None


class PlanReviewRequest(BaseModel):
    action: Literal["approve", "reject"]
    comment: str | None = Field(None, max_length=255)


class PlanOut(ORMModel):
    id: int
    plan_no: str
    route_code: str
    element_id: str
    plan_month: str
    pci_value: float | None
    top_distress: str | None
    suggestion: str
    spec_ref: dict | None
    priority: str | None
    status: int
    reviewer_id: int | None
    review_comment: str | None
    published_at: datetime | None
    created_at: datetime | None


class KnowledgeFileOut(ORMModel):
    id: int
    file_no: str
    filename: str
    file_type: str
    size_bytes: int
    chunk_count: int
    char_count: int
    doc_code: str | None
    effective_date: date | None
    status: int
    uploaded_by: int | None
    created_at: datetime | None


class ChunkOut(BaseModel):
    chunk_no: str
    chunk_index: int
    content: str
    source_name: str
    doc_code: str | None = None
    clause_no: str | None = None
    page_no: int | None = None
    char_start: int | None = None
    char_end: int | None = None
    embedding_dim: int | None = None
    tokens_count: int | None = None


class SearchHit(BaseModel):
    chunk_no: str
    content: str
    source_name: str
    doc_code: str | None = None
    clause_no: str | None = None
    page_no: int | None = None
    score: float
    bm25_score: float
    vector_score: float
    effective_date: date | None = None
    source_type: str = "upload"
