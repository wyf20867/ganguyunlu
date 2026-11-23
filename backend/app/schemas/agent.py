"""Agent 问答与智能体平台（模型服务 / 编排 / 问答评估）的请求/响应模型。"""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.base import ORMModel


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
    # 可视化拖拽编排图；不传 / 传 null 表示不修改（保留原图）。
    # 前端「重置画布」时传入一份新的默认图结构即可覆盖。
    graph: dict | None = Field(
        None,
        description="拖拽编排图，结构 {'nodes': [...], 'edges': [...]}；无此字段时不改动已有图",
    )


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
