"""SQLAlchemy 2.0 模型：与设计文档第五章逐字段对应。

10 张业务表（t_user/t_route/t_route_element/t_inspection_record/t_inspection_item/
t_maintenance_plan/t_work_order/t_knowledge_doc/t_review_log/t_operation_log）
+ 5 张支撑表（文档知识库 RAG 与 Agent 验收所需：t_knowledge_file/t_knowledge_chunk/
t_agent_run/t_agent_step/t_idempotency）
+ 4 张智能体平台支撑表（t_model_provider/t_orchestration_config/t_eval_case/t_eval_run）。
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CHAR,
    Date,
    DateTime,
    Integer,
    JSON,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

ID = BigInteger().with_variant(Integer, "sqlite")


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)


class User(Base):
    __tablename__ = "t_user"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    real_name: Mapped[str | None] = mapped_column(String(50))
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="viewer")
    station_code: Mapped[str | None] = mapped_column(String(50))
    phone: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    is_deleted: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)


class Route(Base):
    __tablename__ = "t_route"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    route_code: Mapped[str] = mapped_column(String(10), unique=True, nullable=False)
    route_name: Mapped[str] = mapped_column(String(100), nullable=False)
    start_stk: Mapped[str] = mapped_column(String(20), nullable=False)
    end_stk: Mapped[str] = mapped_column(String(20), nullable=False)
    length_km: Mapped[float] = mapped_column(Numeric(8, 3), nullable=False)
    pavement_type: Mapped[str | None] = mapped_column(String(20))
    admin_unit: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    is_deleted: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())


class RouteElement(Base):
    __tablename__ = "t_route_element"
    __table_args__ = (
        UniqueConstraint("element_id", name="uk_element_id"),
    )

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    element_id: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    route_code: Mapped[str] = mapped_column(String(10), nullable=False)
    start_stk: Mapped[str] = mapped_column(String(20), nullable=False)
    end_stk: Mapped[str] = mapped_column(String(20), nullable=False)
    component_type: Mapped[str] = mapped_column(String(20), nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    lrs_start: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    lrs_end: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    geom_type: Mapped[str] = mapped_column(String(20), default="LineString")
    geometry: Mapped[dict | None] = mapped_column(JSON)
    ifc_guid: Mapped[str | None] = mapped_column(String(36))
    pci_value: Mapped[float | None] = mapped_column(Numeric(5, 2))
    is_deleted: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())


class InspectionRecord(Base):
    __tablename__ = "t_inspection_record"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    record_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    route_code: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    stk_raw: Mapped[str | None] = mapped_column(String(20))
    inspector: Mapped[str | None] = mapped_column(String(50))
    inspect_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    photo_count: Mapped[int] = mapped_column(SmallInteger, default=0)
    track_file: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, index=True)
    confidence: Mapped[float | None] = mapped_column(Numeric(4, 3))
    need_manual: Mapped[int] = mapped_column(SmallInteger, default=0)
    created_by: Mapped[int | None] = mapped_column(ID)
    is_deleted: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)


class InspectionItem(Base):
    __tablename__ = "t_inspection_item"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    item_id: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    record_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    element_id: Mapped[str | None] = mapped_column(String(50), index=True)
    attach_method: Mapped[str | None] = mapped_column(String(20))
    attach_confidence: Mapped[float | None] = mapped_column(Numeric(4, 3))
    stk: Mapped[str] = mapped_column(String(20), nullable=False)
    distress_type: Mapped[str] = mapped_column(String(20), nullable=False)
    severity: Mapped[str] = mapped_column(String(10), nullable=False)
    quantity: Mapped[dict | None] = mapped_column(JSON)
    spec_ref: Mapped[dict | None] = mapped_column(JSON)
    confirmed_by: Mapped[int] = mapped_column(ID, nullable=False)
    confirmed_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())


class MaintenancePlan(Base):
    __tablename__ = "t_maintenance_plan"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    plan_no: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    route_code: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    element_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    plan_month: Mapped[str] = mapped_column(CHAR(7), nullable=False, index=True)
    pci_value: Mapped[float | None] = mapped_column(Numeric(5, 2))
    top_distress: Mapped[str | None] = mapped_column(String(20))
    suggestion: Mapped[str] = mapped_column(String(200), nullable=False)
    spec_ref: Mapped[dict | None] = mapped_column(JSON)
    priority: Mapped[str | None] = mapped_column(String(10))
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, index=True)
    reviewer_id: Mapped[int | None] = mapped_column(ID)
    review_comment: Mapped[str | None] = mapped_column(String(255))
    published_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())


class WorkOrder(Base):
    __tablename__ = "t_work_order"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    order_no: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    record_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    element_id: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    plan_id: Mapped[int | None] = mapped_column(ID)
    distress_type: Mapped[str] = mapped_column(String(20), nullable=False)
    severity: Mapped[str] = mapped_column(String(10), nullable=False)
    assignee: Mapped[str | None] = mapped_column(String(50))
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0, index=True)
    dispatched_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    receipt_no: Mapped[str | None] = mapped_column(String(50))
    cost_yuan: Mapped[float | None] = mapped_column(Numeric(10, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)


class KnowledgeDoc(Base):
    __tablename__ = "t_knowledge_doc"
    __table_args__ = (UniqueConstraint("doc_code", "clause_no", "version", name="uk_doc_clause"),)

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    doc_code: Mapped[str] = mapped_column(String(50), nullable=False)
    clause_no: Mapped[str] = mapped_column(String(30), nullable=False)
    title: Mapped[str | None] = mapped_column(String(200))
    content: Mapped[str] = mapped_column(Text, nullable=False)
    distress_types: Mapped[str | None] = mapped_column(String(200))
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    expire_date: Mapped[date | None] = mapped_column(Date)
    version: Mapped[str] = mapped_column(String(20), nullable=False)
    source_file: Mapped[str | None] = mapped_column(String(200))
    indexed_at: Mapped[datetime | None] = mapped_column(DateTime)
    is_deleted: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)


class ReviewLog(Base):
    __tablename__ = "t_review_log"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    biz_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    biz_id: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str | None] = mapped_column(String(20))
    operator_id: Mapped[int] = mapped_column(ID, nullable=False)
    comment: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())


class OperationLog(Base):
    __tablename__ = "t_operation_log"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    trace_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    actor_id: Mapped[int | None] = mapped_column(ID)
    action: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    target: Mapped[str | None] = mapped_column(String(100))
    request: Mapped[dict | None] = mapped_column(JSON)
    response: Mapped[dict | None] = mapped_column(JSON)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    result: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())


# ---------------- RAG / Agent 支撑表 ----------------


class KnowledgeFile(Base):
    """上传的原始资料：txt/md/pdf/docx。"""

    __tablename__ = "t_knowledge_file"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    file_no: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    filename: Mapped[str] = mapped_column(String(200), nullable=False)
    file_type: Mapped[str] = mapped_column(String(20), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    checksum: Mapped[str | None] = mapped_column(String(64))
    storage_path: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)  # 1 已索引 2 失败
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    char_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    doc_code: Mapped[str | None] = mapped_column(String(50))
    effective_date: Mapped[date | None] = mapped_column(Date)
    uploaded_by: Mapped[int | None] = mapped_column(ID)
    is_deleted: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)


class KnowledgeChunk(Base):
    """检索片段：正文 + 元数据 + 向量。"""

    __tablename__ = "t_knowledge_chunk"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    chunk_no: Mapped[str] = mapped_column(String(48), unique=True, nullable=False)
    file_id: Mapped[int | None] = mapped_column(ID, index=True)
    doc_id: Mapped[int | None] = mapped_column(ID, index=True)
    source_name: Mapped[str] = mapped_column(String(200), nullable=False)
    doc_code: Mapped[str | None] = mapped_column(String(50))
    clause_no: Mapped[str | None] = mapped_column(String(30))
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    char_start: Mapped[int | None] = mapped_column(Integer)
    char_end: Mapped[int | None] = mapped_column(Integer)
    page_no: Mapped[int | None] = mapped_column(Integer)
    effective_date: Mapped[date | None] = mapped_column(Date)
    expire_date: Mapped[date | None] = mapped_column(Date)
    tokens: Mapped[list | None] = mapped_column(JSON)
    embedding: Mapped[list | None] = mapped_column(JSON)
    embedding_model: Mapped[str | None] = mapped_column(String(60))
    is_deleted: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())


class AgentRun(Base):
    __tablename__ = "t_agent_run"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    run_no: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    planner: Mapped[str] = mapped_column(String(20), nullable=False, default="local")
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=9)  # 0 成功 1 失败 2 部分成功 9 运行中
    answer: Mapped[str | None] = mapped_column(Text)
    citations: Mapped[list | None] = mapped_column(JSON)
    steps_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_steps: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    actor_id: Mapped[int | None] = mapped_column(ID)
    error_message: Mapped[str | None] = mapped_column(String(255))
    # 终止原因：正常结束 / 已达到最大步数 / 预算用尽 / 模型失败，便于运行记录自解释
    stop_reason: Mapped[str | None] = mapped_column(String(120))
    # 会话分组：同一次连续对话的多次运行共享一个 session_no（旧记录为空，按单轮会话展示）
    session_no: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())


class AgentStep(Base):
    __tablename__ = "t_agent_step"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ID, nullable=False, index=True)
    step_index: Mapped[int] = mapped_column(Integer, nullable=False)
    tool_name: Mapped[str] = mapped_column(String(50), nullable=False)
    tool_input: Mapped[dict | None] = mapped_column(JSON)
    tool_output: Mapped[dict | None] = mapped_column(JSON)
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)  # 0 成功 1 失败 2 拒绝 3 跳过
    error_message: Mapped[str | None] = mapped_column(String(255))
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())


class IdempotencyKey(Base):
    __tablename__ = "t_idempotency"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    idem_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    scope: Mapped[str] = mapped_column(String(50), nullable=False)
    response: Mapped[dict] = mapped_column(JSON, nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())


# ---------------- 智能体平台支撑表（问答评估 / 模型服务管理 / 智能体编排） ----------------


class ModelProvider(Base):
    """模型服务商：模型服务管理页维护；密钥混淆存储，接口不回显原文。"""

    __tablename__ = "t_model_provider"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    vendor: Mapped[str] = mapped_column(String(20), nullable=False, default="custom")  # deepseek/dashscope/custom
    model: Mapped[str] = mapped_column(String(60), nullable=False)
    base_url: Mapped[str] = mapped_column(String(200), nullable=False)
    api_key: Mapped[str] = mapped_column(Text, nullable=False, default="")
    is_default: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    enabled: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    remark: Mapped[str | None] = mapped_column(String(200))
    is_deleted: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)


class OrchestrationConfig(Base):
    """智能体编排配置：单行表，问答链路实时读取。"""

    __tablename__ = "t_orchestration_config"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    agent_name: Mapped[str] = mapped_column(String(50), nullable=False, default="甘谷云路学习助手")
    system_prompt: Mapped[str | None] = mapped_column(Text)
    temperature: Mapped[float] = mapped_column(Numeric(3, 2), nullable=False, default=0.30)
    retrieval_enabled: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    top_k: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    # 可视化拖拽编排图：JSON 字符串，结构 {"nodes": [...], "edges": [...]}。
    # 为空时前端按默认 3 节点链路（接收问题→知识检索→组装回答）生成，保持历史行为。
    graph_json: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)


class AgentFlow(Base):
    """可视化编排方案：画布节点与连线以 JSON 存储，同一时刻仅一个方案启用。"""

    __tablename__ = "t_agent_flow"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False, default="默认编排")
    nodes_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    edges_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    is_active: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)


class EvalCase(Base):
    """RAG 评估用例：固定问题 + 预期依据关键词 + 最低来源要求。"""

    __tablename__ = "t_eval_case"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    case_no: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    expect_keywords: Mapped[str | None] = mapped_column(String(200))  # 顿号/逗号分隔，空 = 只要求有召回
    min_sources: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    enabled: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=1)
    remark: Mapped[str | None] = mapped_column(String(200))
    is_deleted: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)


class EvalRun(Base):
    """RAG 评估运行记录：逐用例结果存 detail JSON。"""

    __tablename__ = "t_eval_run"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    run_no: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    run_name: Mapped[str | None] = mapped_column(String(100))
    k: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    with_answer: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    mode: Mapped[str | None] = mapped_column(String(10), default="hybrid")  # hybrid / vector / keyword
    review: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)  # 0 未评 1 认可 2 需改进
    total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    passed: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    hit_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    grounded_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=9)  # 0 成功 1 失败 9 运行中
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    detail: Mapped[list | None] = mapped_column(JSON)
    actor_id: Mapped[int | None] = mapped_column(ID)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, server_default=func.now())
