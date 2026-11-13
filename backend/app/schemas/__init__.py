"""Pydantic v2 请求/响应模型（按业务域拆分）。

原先 385 行全部堆在 __init__.py 里，现按域拆成独立模块：
    base.py         分页 / ORM 直出 / 通用过滤器
    auth.py         登录与用户管理
    inspection.py   巡查记录、抽取、挂接、确认
    road.py         路段底座
    knowledge.py    知识库、检索、养护建议
    work_order.py   工单
    agent.py        Agent 问答与智能体平台

本文件统一 re-export，对外用法保持 `from app.schemas import X` 不变，
因此 16 个 API 模块无需改动。
"""
from __future__ import annotations

from app.schemas.agent import (
    AgentRunRequest,
    AgentStepOut,
    EvalCaseRequest,
    EvalRunRequest,
    ModelProviderRequest,
    OrchestrationRequest,
)
from app.schemas.auth import (
    LoginData,
    LoginRequest,
    UserBrief,
    UserCreate,
    UserUpdate,
)
from app.schemas.base import BaseFilter, ORMModel, PageQuery
from app.schemas.inspection import (
    AttachData,
    ConfirmRequest,
    ExtractData,
    ExtractedFields,
    InspectionCreate,
    InspectionItemOut,
    InspectionOut,
    QuantityModel,
    RejectRequest,
    SpecRefModel,
)
from app.schemas.knowledge import (
    ChunkOut,
    KnowledgeFileOut,
    KnowledgeSearchRequest,
    PlanOut,
    PlanReviewRequest,
    PlanSuggestRequest,
    RAGAskRequest,
    SearchHit,
)
from app.schemas.road import ElementOut, RouteOut
from app.schemas.work_order import (
    WorkOrderCreate,
    WorkOrderOut,
    WorkOrderStatusRequest,
)

__all__ = [
    # base
    "ORMModel",
    "PageQuery",
    "BaseFilter",
    # auth
    "LoginRequest",
    "LoginData",
    "UserBrief",
    "UserCreate",
    "UserUpdate",
    # inspection
    "InspectionCreate",
    "QuantityModel",
    "SpecRefModel",
    "ExtractedFields",
    "ExtractData",
    "AttachData",
    "ConfirmRequest",
    "RejectRequest",
    "InspectionItemOut",
    "InspectionOut",
    # road
    "RouteOut",
    "ElementOut",
    # knowledge
    "KnowledgeSearchRequest",
    "RAGAskRequest",
    "PlanSuggestRequest",
    "PlanReviewRequest",
    "PlanOut",
    "KnowledgeFileOut",
    "ChunkOut",
    "SearchHit",
    # work_order
    "WorkOrderCreate",
    "WorkOrderStatusRequest",
    "WorkOrderOut",
    # agent
    "AgentRunRequest",
    "AgentStepOut",
    "ModelProviderRequest",
    "OrchestrationRequest",
    "EvalCaseRequest",
    "EvalRunRequest",
]
