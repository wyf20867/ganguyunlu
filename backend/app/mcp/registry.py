"""MCP 原语注册表：tools / resources / resource templates / prompts。

工具描述不重复手写，直接从 `app/services/agent.py` 的 `TOOLS` 与
`_tool_specs_for_llm(role)` 转换，保证 MCP 与本地工具层永远是同一套 10 个工具、
同一套参数 schema；`tools/list` 再按当前账号角色过滤（TOOLS[name]["roles"]）。

资源与提示词改成道路运维语境：路线台账、巡查记录、工单、规范条文、PCI 指标等。
资源内容全部由内存静态字典 / 会话 trace 生成，不查业务表、不新增数据库表。
"""
from __future__ import annotations

from typing import Any

from app.mcp.protocol import openai_schemas_to_mcp
from app.services.agent import TOOLS, _tool_specs_for_llm


# 工具中文展示名：前端工具列表与参数说明统一用中文呈现（MCP 协议 name 仍为英文，保持不变）
TOOL_TITLES: dict[str, str] = {
    "search_knowledge": "检索知识库",
    "search_knowledge_rag": "检索知识库（RAG 增强）",
    "query_route_health": "查询县道路况",
    "query_inspections": "查询巡查记录",
    "get_element_detail": "查询路段单元详情",
    "calculate_metrics": "计算运营指标",
    "query_weather": "查询天气预报",
    "query_weather_alert": "查询天气预警",
    "query_rain_nowcast": "查询分钟级降水",
    "web_search": "联网搜索",
}


def build_tools(role: str | None = None) -> list[dict]:
    """按角色生成 MCP Tool 清单。

    role=None 时返回全部 10 个工具（用于 /mcp/meta 静态清单与能力计数）；
    传入 admin/technician/approver/viewer 时只返回该角色有权调用的工具
    （`_tool_specs_for_llm` 内部已按 TOOLS[name]["roles"] 裁剪）。
    每个 Tool 额外附加 `roles` 字段，便于前端展示「哪些角色可用」；
    并附加 `title`（中文展示名），供前端按角色显示中文名称。
    """
    specs = _tool_specs_for_llm(role)
    tools = openai_schemas_to_mcp(specs)
    for tool in tools:
        name = tool.get("name")
        meta = TOOLS.get(name) or {}
        tool["roles"] = sorted(meta.get("roles") or [])
        tool["title"] = TOOL_TITLES.get(name, name)
    return tools


# 全量工具清单（静态，供 /mcp/meta、describe、completion 候选值使用）
MCP_TOOLS: list[dict] = build_tools(None)
MCP_TOOL_NAMES: list[str] = [t["name"] for t in MCP_TOOLS]


RESOURCES: list[dict] = [
    {
        "uri": "gl://routes/ledger",
        "name": "路线台账",
        "description": "县道路线编码、起讫桩号、里程、路面类型与管养单位的字段口径与编码规则",
        "mimeType": "application/json",
    },
    {
        "uri": "gl://inspections/recent",
        "name": "巡查记录台账",
        "description": "巡查记录状态字典（待确认/已确认/已派工/已驳回）、置信度与人工复核口径",
        "mimeType": "application/json",
    },
    {
        "uri": "gl://workorders/board",
        "name": "工单闭环看板",
        "description": "工单状态机、派工/完工/回单字段与闭环率、贯通时延指标口径",
        "mimeType": "application/json",
    },
    {
        "uri": "gl://knowledge/clauses",
        "name": "规范条文索引",
        "description": "养护规范条文的编号、条号、版本、病害类型模型与检索约定",
        "mimeType": "application/json",
    },
    {
        "uri": "gl://pci/indicators",
        "name": "PCI 路面状况指标",
        "description": "PCI 分级标准、计算口径与薄弱单元（PCI<70）判定阈值",
        "mimeType": "application/json",
    },
    {
        "uri": "gl://schema/tables",
        "name": "业务表结构",
        "description": "全部 ORM 表与字段名（只读、不含数据，供模型理解数据模型或写查询）",
        "mimeType": "application/json",
    },
    {
        "uri": "gl://agent/latest-run",
        "name": "最近一次经 MCP 运行",
        "description": "内存协议追踪中最近一次 tools/call 的方法、耗时与结果摘要（脱敏）",
        "mimeType": "application/json",
    },
    {
        "uri": "gl://mcp/capabilities",
        "name": "MCP 能力声明",
        "description": "本 Server 支持的能力、协议版本、工具来源与传输方式",
        "mimeType": "application/json",
    },
]

RESOURCE_TEMPLATES: list[dict] = [
    {
        "uriTemplate": "gl://tools/{tool_name}",
        "name": "工具参数结构",
        "description": "按工具名读取该工具完整的输入参数定义与可用角色",
        "example": "gl://tools/query_route_health",
        "mimeType": "application/json",
    },
    {
        "uriTemplate": "gl://routes/{route_code}",
        "name": "单条路线台账",
        "description": "按路线编码（形如 X101）读取该路线的台账字段模板",
        "example": "gl://routes/X101",
        "mimeType": "application/json",
    },
    {
        "uriTemplate": "gl://knowledge/clauses/{doc_code}",
        "name": "按规范编号的条文索引",
        "description": "按规范编号读取该规范下的条文索引结构模板",
        "example": "gl://knowledge/clauses/JTG 5120-2021",
        "mimeType": "application/json",
    },
]

PROMPTS: list[dict] = [
    {
        "name": "distress-disposal",
        "description": "路面病害（裂缝/坑槽/车辙等）处置研判与养护建议提示词",
        "arguments": [
            {"name": "distress_type", "description": "病害类型，如 裂缝类 / 坑槽 / 车辙", "required": True},
            {"name": "route_code", "description": "路线编码，形如 X101，可留空", "required": False},
            {"name": "stk", "description": "桩号，如 K12+000，可留空", "required": False},
        ],
    },
    {
        "name": "inspection-handover",
        "description": "巡查交接班风险提示与养护日报生成提示词",
        "arguments": [
            {"name": "route_code", "description": "路线编码，形如 X101", "required": True},
            {"name": "date", "description": "班次日期 YYYY-MM-DD，可留空", "required": False},
        ],
    },
    {
        "name": "citation-audit",
        "description": "核查回答里的规范名称与条号是否确有检索依据",
        "arguments": [
            {"name": "question", "description": "原始提问", "required": True},
            {"name": "answer", "description": "待核查的回答", "required": True},
        ],
    },
    {
        "name": "tool-plan",
        "description": "让模型先规划该调用哪几个 MCP 工具，再决定顺序",
        "arguments": [
            {"name": "question", "description": "用户问题", "required": True},
        ],
    },
]

# completion/complete 的候选值来源（工具名、资源 URI、提示词参数、路线/病害枚举）
COMPLETION_VALUES: dict[str, list[str]] = {
    "tool_name": MCP_TOOL_NAMES,
    "resource_uri": [r["uri"] for r in RESOURCES],
    "prompt_name": [p["name"] for p in PROMPTS],
    "route_code": ["X101", "X102", "X103", "X201", "X301"],
    "distress_type": ["裂缝类", "坑槽", "车辙", "松散", "沉陷", "泛油", "修补不良", "其他"],
    "entity": ["routes", "inspections", "work_orders", "clauses", "pci"],
    "city": ["甘谷县", "天水市", "秦安县", "武山县", "兰州", "西安"],
}

# 资源 URI 模板 -> 具体 URI 的示例（供前端输入框默认填充）
SAMPLE_RESOURCE_URI = "gl://tools/query_route_health"


def tools_by_role(role: str | None) -> list[dict[str, Any]]:
    """tools/list 使用：按角色过滤后的工具清单（build_tools 的语义化别名）。"""
    return build_tools(role)
