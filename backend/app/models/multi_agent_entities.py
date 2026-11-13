"""多智能体协同研判运行记录（扩展能力，独立于单 Agent 链路）。

一次协同 = 1 条主记录 t_multi_agent_run + N 条子记录 t_multi_agent_step：
- 主记录：问题、协调 Agent 的派发计划、共享事实板、最终答复、状态与终止原因；
- 子记录：每个智能体（含协调与审核）各自的任务、工具调用、结果摘要、耗时、失败原因；
- parent_step_id 指向协调 Agent 的步骤，形成可展开的父子运行链。

刻意不复用 t_agent_run / t_agent_step：单 Agent 的「工具轮次轨迹」与多 Agent 的
「角色 / 依赖轨迹」结构不同，分开存才不会破坏原有运行记录页的数据口径。

表创建由 main.py 的 Base.metadata.create_all 完成；接入时需在 create_all 之前
导入本模块（例如 main.py 里 `from app.models import multi_agent_entities`），
或经由 app.api.multi_agent_api 的导入链间接注册到 Base.metadata。
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

# 与 entities.py 保持一致的写法：SQLite 下用 Integer 变体，保证自增主键可用
ID = BigInteger().with_variant(Integer, "sqlite")


class MultiAgentRun(Base):
    """一次多智能体协同研判的主记录。"""

    __tablename__ = "t_multi_agent_run"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(ID, comment="提问人 t_user.id")
    question: Mapped[str] = mapped_column(String(500), nullable=False, comment="用户问题")
    scenario: Mapped[str | None] = mapped_column(String(200), comment="协调 Agent 判定的场景")
    plan: Mapped[str | None] = mapped_column(Text, comment="派发计划 JSON")
    plan_source: Mapped[str] = mapped_column(
        String(16), default="model", comment="model / rule：计划是否由模型产出"
    )
    blackboard: Mapped[str | None] = mapped_column(Text, comment="共享事实板 JSON")
    final_answer: Mapped[str | None] = mapped_column(Text, comment="审核 Agent 汇总答复")
    status: Mapped[str] = mapped_column(
        String(16), default="success", comment="success / partial / failed / timeout"
    )
    termination_reason: Mapped[str | None] = mapped_column(
        String(32), comment="review_done / plan_fallback / timeout / exception / client_abort"
    )
    error_message: Mapped[str | None] = mapped_column(Text, comment="失败原因")
    agent_count: Mapped[int] = mapped_column(Integer, default=0, comment="参与的智能体数量")
    tool_calls: Mapped[int] = mapped_column(Integer, default=0, comment="真实工具调用次数")
    elapsed_ms: Mapped[int] = mapped_column(Integer, default=0, comment="总耗时毫秒")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, server_default=func.now()
    )


class MultiAgentStep(Base):
    """每个智能体一步执行明细，parent_step_id 挂在协调 Agent 步骤之下。"""

    __tablename__ = "t_multi_agent_step"

    id: Mapped[int] = mapped_column(ID, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(
        ID, ForeignKey("t_multi_agent_run.id"), nullable=False, index=True
    )
    parent_step_id: Mapped[int | None] = mapped_column(ID, comment="父步骤（协调 Agent）")
    seq: Mapped[int] = mapped_column(Integer, default=0, comment="执行顺序")
    agent_role: Mapped[str] = mapped_column(
        String(32), comment="coordinator / data_agent / weather_agent / policy_agent / reviewer"
    )
    agent_name: Mapped[str] = mapped_column(String(50), comment="中文角色名")
    phase: Mapped[str] = mapped_column(String(16), comment="plan / work / review")
    task: Mapped[str | None] = mapped_column(Text, comment="协调 Agent 派发的子任务")
    depends_on: Mapped[str | None] = mapped_column(String(100), comment="依赖的角色，逗号分隔")
    status: Mapped[str] = mapped_column(
        String(16), default="running", comment="success / failed / skipped"
    )
    tool_trace: Mapped[str | None] = mapped_column(Text, comment="该智能体的工具调用 JSON")
    result_brief: Mapped[str | None] = mapped_column(Text, comment="该智能体写入事实板的结论")
    citations: Mapped[str | None] = mapped_column(Text, comment="引用 JSON")
    error: Mapped[str | None] = mapped_column(Text, comment="失败原因")
    elapsed_ms: Mapped[int] = mapped_column(Integer, default=0, comment="耗时毫秒")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.now, server_default=func.now()
    )
