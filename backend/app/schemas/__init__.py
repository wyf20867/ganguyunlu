"""Pydantic v2 请求/响应模型。"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class PageQuery(BaseModel):
    page: int = Field(1, ge=1, description="页码，从 1 开始")
    page_size: int = Field(20, ge=1, le=100, description="每页条数，最大 100")


# ---------------- 认证 ----------------
class LoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=64)


class UserBrief(ORMModel):
    id: int
    username: str
    real_name: str | None = None
    role: str
    station_code: str | None = None
    phone: str | None = None
    status: int
    created_at: datetime | None = None


class LoginData(BaseModel):
    token: str
    expires_in: int
    user: UserBrief


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_]+$")
    password: str = Field(..., min_length=6, max_length=64)
    real_name: str | None = Field(None, max_length=50)
    role: Literal["admin", "technician", "approver", "viewer"] = "viewer"
    station_code: str | None = Field("甘谷县公路养护管理站", max_length=50)
    phone: str | None = Field(None, max_length=20)
    status: int = Field(1, ge=0, le=1)


class UserUpdate(BaseModel):
    real_name: str | None = Field(None, max_length=50)
    role: Literal["admin", "technician", "approver", "viewer"] | None = None
    station_code: str | None = Field(None, max_length=50)
    phone: str | None = Field(None, max_length=20)
    status: int | None = Field(None, ge=0, le=1)
    password: str | None = Field(None, min_length=6, max_length=64)


# ---------------- 巡查 ----------------
class InspectionCreate(BaseModel):
    # 口语化录入：路线/桩号可不填，由后端从 raw_text 自动识别（识别不到时置空，抽取/确认阶段再补）
    route_code: str | None = Field(None, min_length=3, max_length=10)
    raw_text: str = Field(..., min_length=5, max_length=5000)
    stk_raw: str | None = Field(None, max_length=20)
    inspector: str | None = Field(None, max_length=50)
    inspect_time: datetime | None = None
    photo_count: int = Field(0, ge=0, le=99)
    track_file: str | None = Field(None, max_length=200)
    # 上传接口暂存的照片文件名（tmp_ 前缀），创建记录时归档为 {record_id}_{n}
    photo_files: list[str] = Field(default_factory=list)


class QuantityModel(BaseModel):
    length_m: float | None = Field(None, ge=0, le=10000)
    width_mm: float | None = Field(None, ge=0, le=1000)
    area_m2: float | None = Field(None, ge=0, le=10000)
    depth_mm: float | None = Field(None, ge=0, le=1000)


class SpecRefModel(BaseModel):
    code: str = Field(..., max_length=50)
    clause: str = Field(..., max_length=30)
    version: str = Field(..., max_length=20)


class ExtractedFields(BaseModel):
    route_code: str
    stk: str
    distress_type: str
    severity: str
    quantity: QuantityModel
    spec_ref: SpecRefModel | None = None
    suggestion: str | None = None


class ExtractData(BaseModel):
    record_id: str
    fields: ExtractedFields | None = None
    confidence: float
    need_manual: bool
    manual_reasons: list[str] = []
    retry_count: int = 0
    clause_matched: bool = True


class AttachData(BaseModel):
    record_id: str
    element_id: str | None
    attach_method: str
    attach_confidence: float
    offset_m: float
    route_code: str
    stk: str | None
    component_type: str | None
    geometry: dict[str, Any] | None = None
    queue: str = "attached"


class ConfirmRequest(BaseModel):
    route_code: str = Field(..., min_length=3, max_length=10)
    stk: str = Field(..., max_length=20)
    distress_type: Literal[
        "裂缝类", "坑槽", "车辙", "松散", "沉陷", "泛油", "修补不良", "其他"
    ]
    severity: Literal["轻", "中", "重"]
    quantity: QuantityModel = Field(default_factory=QuantityModel)
    spec_ref: SpecRefModel | None = None
    suggestion: str | None = Field(None, max_length=200)
    element_id: str | None = Field(None, max_length=50)
    attach_method: str | None = Field(None, max_length=20)
    attach_confidence: float | None = Field(None, ge=0, le=1)
    manual_review: bool = Field(False, description="低置信度记录需勾选逐字段人工核对")
    comment: str | None = Field(None, max_length=255)


class RejectRequest(BaseModel):
    reason: str = Field(..., min_length=2, max_length=255)


class InspectionItemOut(ORMModel):
    item_id: str
    record_id: str
    element_id: str | None
    attach_method: str | None
    attach_confidence: float | None
    stk: str
    distress_type: str
    severity: str
    quantity: dict | None
    spec_ref: dict | None
    confirmed_by: int
    confirmed_at: datetime


class InspectionOut(ORMModel):
    id: int
    record_id: str
    route_code: str
    raw_text: str
    stk_raw: str | None
    inspector: str | None
    inspect_time: datetime
    photo_count: int
    track_file: str | None
    status: int
    confidence: float | None
    need_manual: int
    created_at: datetime | None
    updated_at: datetime | None


# ---------------- 路段底座 ----------------
class RouteOut(ORMModel):
    route_code: str
    route_name: str
    start_stk: str
    end_stk: str
    length_km: float
    pavement_type: str | None
    admin_unit: str | None
    status: int


class ElementOut(ORMModel):
    element_id: str
    route_code: str
    start_stk: str
    end_stk: str
    component_type: str
    seq: int
    lrs_start: float
    lrs_end: float
    geom_type: str | None
    geometry: dict | None
    pci_value: float | None
    created_at: datetime | None


# ---------------- 检索 / 建议 ----------------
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


# ---------------- 工单 ----------------
class WorkOrderCreate(BaseModel):
    plan_id: int | None = None
    record_id: str | None = None
    element_id: str | None = None
    assignee: str | None = Field(None, max_length=50)
    cost_yuan: float | None = Field(None, ge=0)


class WorkOrderStatusRequest(BaseModel):
    action: Literal["finish", "cancel"]
    receipt_no: str | None = Field(None, max_length=50)
    finished_at: datetime | None = None
    cost_yuan: float | None = Field(None, ge=0)
    comment: str | None = Field(None, max_length=255)


# ---------------- Agent ----------------
class AgentRunRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=1000)
    max_steps: int = Field(5, ge=1, le=8)
    force_local: bool = False
    rag_mode: str | None = Field(None, description="None=单链路（RAG 知识检索 + 业务工具统一编排）；no_rag=关闭知识检索")
    session_no: str | None = Field(None, max_length=40, description="会话分组号；同一次连续对话共享")
    thinking: bool = Field(False, description="深度思考：复盘推理路径（额外轻量调用，失败不影响回答）")
    history: list[dict] | None = Field(None, description="前端回灌的多轮上下文 [{role,content}]，最多保留最近 20 条")
    mode: str = Field("quick", description="thinking=思考模式（含推理复盘）/ quick=快速回答；前端显式传值")
    tool_source: str = Field("local", description="local=本地工具层 / mcp=经 MCP 协议 tools/call 调用工具")
    mcp_transport: str = Field("inprocess", description="MCP 传输方式：inprocess / http / stdio")


class AgentStepOut(ORMModel):
    step_index: int
    tool_name: str
    tool_input: dict | None
    tool_output: dict | None
    status: int
    error_message: str | None
    latency_ms: int | None
    created_at: datetime | None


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


class WorkOrderOut(ORMModel):
    id: int
    order_no: str
    record_id: str
    element_id: str
    plan_id: int | None
    distress_type: str
    severity: str
    assignee: str | None
    status: int
    dispatched_at: datetime
    finished_at: datetime | None
    receipt_no: str | None
    cost_yuan: float | None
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


class _BaseFilter(BaseModel):
    @field_validator("page", "page_size", check_fields=False)
    @classmethod
    def _positive(cls, value: int) -> int:
        return value

# ---------------- 智能体平台（模型服务 / 编排 / 问答评估） ----------------
class ModelProviderRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    vendor: str = Field("custom", max_length=20)
    model: str = Field(..., min_length=1, max_length=60)
    base_url: str = Field(..., min_length=1, max_length=200)
    api_key: str = Field("", max_length=400, description="新增必填；编辑留空表示不修改")
    is_default: bool = False
    enabled: bool = True
    remark: str | None = Field(None, max_length=200)


class OrchestrationRequest(BaseModel):
    agent_name: str = Field("甘谷云路学习助手", max_length=50)
    system_prompt: str | None = Field(None, max_length=4000)
    temperature: float = Field(0.3, ge=0, le=1)
    retrieval_enabled: bool = True
    top_k: int = Field(3, ge=1, le=10)


class EvalCaseRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=500)
    expect_keywords: str | None = Field(None, max_length=200)
    min_sources: int = Field(1, ge=0, le=10)
    enabled: bool = True
    remark: str | None = Field(None, max_length=200)


class EvalRunRequest(BaseModel):
    run_name: str | None = Field(None, max_length=100)
    k: int = Field(5, ge=1, le=20)
    with_answer: bool = False
    mode: str = Field("hybrid", description="hybrid / vector / keyword")
    rerun_of: str | None = Field(None, max_length=32, description="重跑指定运行：沿用其 k / with_answer / mode")
    case_ids: list[int] | None = Field(None, description="不传 = 全部启用用例")
