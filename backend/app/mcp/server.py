"""MCP Server：把甘谷云路的工具、道路运维资源与提示词模板暴露为 MCP 原语。

- 传输无关：`dispatch()` 只处理一条 JSON-RPC 2.0 消息，stdio / HTTP / 进程内共用
- 工具真实执行：不另写一套业务实现，直接调用 `app.services.agent.execute_tool`，
  角色权限、参数校验、结构化返回、失败处理全部沿用主链路；`tools/list` 再按当前
  账号角色过滤（TOOLS[name]["roles"]），模型不会看到自己无权调用的工具
- 资源只读：路线台账、巡查记录、工单、规范条文、PCI 指标等全部由内存静态字典 /
  协议追踪生成，只暴露结构与口径，不查业务表、不新增数据库表、不暴露敏感字段
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from app.core.db import Base, SessionLocal
from app.core.errors import BizError
from app.mcp import protocol as P
from app.mcp.registry import (
    COMPLETION_VALUES,
    MCP_TOOLS,
    MCP_TOOL_NAMES,
    PROMPTS,
    RESOURCES,
    RESOURCE_TEMPLATES,
    build_tools,
)
from app.models import entities  # noqa: F401 —— 确保 Base.metadata 中已注册全部 ORM 表
from app.services.agent import TOOLS, execute_tool


@dataclass
class MCPContext:
    """一次协议处理的上下文：传输方式、会话、当前用户、基地址。"""

    transport: str = "inprocess"
    session: P.Session | None = None
    user: Any = None
    base_url: str = ""


class MCPServer:
    def methods(self) -> list[str]:
        return [
            "initialize", "ping",
            "tools/list", "tools/call",
            "resources/list", "resources/templates/list", "resources/read",
            "resources/subscribe", "resources/unsubscribe",
            "prompts/list", "prompts/get",
            "logging/setLevel", "completion/complete",
        ]

    def describe(self, transport: str = "") -> dict:
        return {
            "server": P.SERVER_INFO,
            "protocol_version": P.DEFAULT_PROTOCOL_VERSION,
            "supported_versions": list(P.SUPPORTED_PROTOCOL_VERSIONS),
            "capabilities": P.SERVER_CAPABILITIES,
            "instructions": P.INSTRUCTIONS,
            "methods": self.methods(),
            "transports": ["streamable-http", "stdio", "inprocess"],
            "current_transport": transport,
            "stdio_available": True,
            "stdio_note": "stdio 独立进程入口已移植：backend/scripts/mcp_stdio_server.py；由 StdioTransport 拉起并经环境变量注入角色，可用 streamable-http / stdio / inprocess 三种传输",
            "tools": len(MCP_TOOLS),
            "resources": len(RESOURCES),
            "resource_templates": len(RESOURCE_TEMPLATES),
            "prompts": len(PROMPTS),
            "sessions": len(P.sessions.list()),
            "tool_source": "app.services.agent.TOOLS",
            "role_filtered": True,
            "session_store": "memory",
        }

    # ------------------------------------------------------------------
    # JSON-RPC 分发
    # ------------------------------------------------------------------
    def dispatch(self, message: Any, ctx: MCPContext) -> dict | None:
        """处理一条消息；返回响应 dict，通知类消息返回 None（协议规定不回复）。"""
        if not P.is_valid_request(message):
            msg_id = message.get("id") if isinstance(message, dict) else None
            return P.error_result(msg_id, P.INVALID_REQUEST, "不是合法的 JSON-RPC 2.0 请求")

        method = message["method"]
        params = message.get("params") or {}
        if not isinstance(params, dict):
            params = {}
        self._record(ctx, "request", method, params)

        if P.is_notification(message):
            self._notification(method, params, ctx)
            return None

        try:
            result = self._handle(method, params, ctx)
            response = P.ok_result(message.get("id"), result)
        except P.RpcError as exc:
            response = P.error_result(message.get("id"), exc.code, exc.message, exc.data)
        except Exception as exc:  # noqa: BLE001 —— 协议层不把内部异常抛给传输层
            response = P.error_result(
                message.get("id"), P.INTERNAL_ERROR,
                f"MCP 内部错误：{type(exc).__name__}: {exc}",
            )
        self._record(ctx, "response", method, response)
        return response

    def _record(self, ctx: MCPContext, direction: str, method: str, payload: Any) -> None:
        try:
            text = json.dumps(payload, ensure_ascii=False, default=str)
        except Exception:  # noqa: BLE001
            text = str(payload)
        P.sessions.record(ctx.session, {
            "direction": direction,
            "method": method,
            "transport": ctx.transport,
            "payload": text[:2000],
        })

    def _notification(self, method: str, params: dict, ctx: MCPContext) -> None:
        if method == "notifications/initialized" and ctx.session:
            ctx.session.initialized = True
        elif method == "notifications/cancelled" and ctx.session:
            ctx.session.trace.append({"direction": "notice", "method": method, "reason": params.get("reason")})
        elif method.startswith("notifications/"):
            self._record(ctx, "notice", method, params)

    # ------------------------------------------------------------------
    # 方法与原语
    # ------------------------------------------------------------------
    def _handle(self, method: str, params: dict, ctx: MCPContext) -> dict:
        if method == "initialize":
            version = P.negotiate_version(params.get("protocolVersion"))
            session = P.sessions.create(
                version, params.get("clientInfo"), params.get("clientCapabilities")
            )
            ctx.session = session
            return {
                "protocolVersion": version,
                "capabilities": P.SERVER_CAPABILITIES,
                "serverInfo": P.SERVER_INFO,
                "instructions": P.INSTRUCTIONS,
                "_meta": {
                    "supportedVersions": list(P.SUPPORTED_PROTOCOL_VERSIONS),
                    "sessionId": session.id,
                    "transports": ["streamable-http", "stdio", "inprocess"],
                    "toolSource": "app.services.agent.TOOLS",
                    "role": getattr(ctx.user, "role", None),
                },
            }

        if method == "ping":
            return {"_meta": {"transport": ctx.transport}}

        if method == "tools/list":
            # 按当前账号角色过滤：viewer 看不到巡查/指标类受限工具
            tools = build_tools(getattr(ctx.user, "role", None))
            return {
                "tools": tools,
                "_meta": {
                    "count": len(tools),
                    "total": len(MCP_TOOLS),
                    "role": getattr(ctx.user, "role", None),
                    "filtered": ctx.user is not None,
                    "source": "app.services.agent.TOOLS",
                },
            }

        if method == "tools/call":
            return self._call_tool(params, ctx)

        if method == "resources/list":
            return {"resources": RESOURCES, "_meta": {"count": len(RESOURCES)}}

        if method == "resources/templates/list":
            return {"resourceTemplates": RESOURCE_TEMPLATES}

        if method == "resources/read":
            uri = str(params.get("uri") or "")
            if not uri:
                raise P.RpcError(P.INVALID_PARAMS, "resources/read 缺少 uri")
            text, mime = self._read_resource(uri, ctx)
            return {"contents": [{"uri": uri, "mimeType": mime, "text": text}]}

        if method in ("resources/subscribe", "resources/unsubscribe"):
            uri = str(params.get("uri") or "")
            if ctx.session:
                if method == "resources/subscribe":
                    ctx.session.subscriptions.add(uri)
                else:
                    ctx.session.subscriptions.discard(uri)
            subscribed = uri in (ctx.session.subscriptions if ctx.session else set())
            return {"_meta": {"uri": uri, "subscribed": subscribed}}

        if method == "prompts/list":
            return {"prompts": PROMPTS, "_meta": {"count": len(PROMPTS)}}

        if method == "prompts/get":
            return self._get_prompt(params)

        if method == "logging/setLevel":
            level = str(params.get("level") or "info")
            if ctx.session:
                ctx.session.log_level = level
            return {"_meta": {"level": level}}

        if method == "completion/complete":
            return self._complete(params)

        raise P.RpcError(P.METHOD_NOT_FOUND, f"不支持的 MCP 方法：{method}")

    # ------------------------------------------------------------------
    # 工具：真实执行，复用主链路 execute_tool
    # ------------------------------------------------------------------
    @staticmethod
    def _actor_id(ctx: MCPContext) -> int:
        """取当前用户 id 交给 execute_tool；无鉴权上下文兜底取一个启用的管理员账号。"""
        user = ctx.user
        if user is not None and getattr(user, "id", 0):
            return int(user.id)
        try:
            from app.models.entities import User

            with SessionLocal() as db:
                admin = db.query(User).filter(User.role == "admin", User.status == 1).first()
                if admin:
                    return int(admin.id)
        except Exception:  # noqa: BLE001 —— 兜底失败不应让协议层崩溃
            pass
        return 0

    def _call_tool(self, params: dict, ctx: MCPContext) -> dict:
        name = str(params.get("name") or "")
        arguments = params.get("arguments") or {}
        if name not in MCP_TOOL_NAMES:
            raise P.RpcError(
                P.INVALID_PARAMS,
                f"未知工具 {name}，可用：{', '.join(MCP_TOOL_NAMES)}",
            )
        if not isinstance(arguments, dict):
            raise P.RpcError(P.INVALID_PARAMS, "arguments 必须是 JSON 对象")

        # 角色过滤：与 tools/list 同口径，无权工具在协议层就给出明确错误
        role = getattr(ctx.user, "role", None)
        allowed = (TOOLS.get(name) or {}).get("roles") or set()
        if role and allowed and role not in allowed:
            raise P.RpcError(
                P.INVALID_PARAMS,
                f"当前角色 {role} 无权调用工具 {name}（允许：{', '.join(sorted(allowed))}）",
            )

        actor_id = self._actor_id(ctx)
        error: str | None = None
        try:
            output = execute_tool(name, arguments, actor_id)
        except BizError as exc:
            output = {"error": exc.message}
            error = exc.message
        except Exception as exc:  # noqa: BLE001 —— 工具失败以 isError 返回，不伪造数据
            output = {"error": f"工具执行异常：{type(exc).__name__}: {exc}"}
            error = output["error"]

        text = json.dumps(output, ensure_ascii=False, indent=2, default=str)
        is_error = error is not None or (isinstance(output, dict) and bool(output.get("error")))
        return {
            "content": [{"type": "text", "text": text}],
            "isError": is_error,
            "structuredContent": {
                "ok": not is_error,
                "tool": name,
                "error": error or (output.get("error") if isinstance(output, dict) else None),
                "chars": len(text),
            },
            "_meta": {
                "actor": getattr(ctx.user, "username", None),
                "role": role,
                "transport": ctx.transport,
                "source": "app.services.agent.execute_tool",
            },
        }

    # ------------------------------------------------------------------
    # 资源：只读、内存实现，道路运维语境
    # ------------------------------------------------------------------
    def _read_resource(self, uri: str, ctx: MCPContext) -> tuple[str, str]:
        if uri == "gl://schema/tables":
            # 读 ORM 元数据（内存），不含任何业务数据、不查库、不新增表
            data = {
                t.name: [{"column": c.name, "type": str(c.type)} for c in t.columns]
                for t in Base.metadata.sorted_tables
            }
            return self._json({"tables": data, "count": len(data)})

        if uri == "gl://routes/ledger":
            return self._json({
                "说明": "县道路线台账（t_route）字段口径，内容不含真实数据",
                "字段": {
                    "route_code": "路线编码，形如 X101（X + 3 位数字）",
                    "route_name": "路线名称",
                    "start_stk / end_stk": "起讫桩号，如 K0+000 / K23+500",
                    "length_km": "路线里程（公里）",
                    "pavement_type": "路面类型（沥青/水泥等）",
                    "admin_unit": "管养单位",
                    "status": "台账状态",
                },
                "编码规则": "路线按 500m 划分为路段单元 t_route_element，element_id 形如 X101-K12+000-K12+500-PV-025",
                "相关工具": ["query_route_health", "get_element_detail"],
            })

        if uri == "gl://inspections/recent":
            return self._json({
                "说明": "巡查记录台账（t_inspection_record / t_inspection_item）字段与状态字典",
                "状态": {"0": "待确认", "1": "已确认", "2": "已派工", "3": "已驳回"},
                "字段": {
                    "record_id": "巡查记录编号",
                    "route_code": "所属路线编码",
                    "stk_raw": "原始桩号描述",
                    "inspect_time": "巡查时间",
                    "confidence": "结构化抽取置信度",
                    "need_manual": "是否需要人工复核",
                    "distress_type / severity": "病害类型与严重程度（t_inspection_item）",
                },
                "相关工具": ["query_inspections"],
            })

        if uri == "gl://workorders/board":
            return self._json({
                "说明": "工单闭环看板（t_work_order / t_maintenance_plan）状态机与指标口径",
                "工单状态": {"0": "未完工/待处置", "1": "处置中", "2": "已完工待验收", "3": "已闭环"},
                "建议状态": {"0": "待审核", "1": "已发布", "2": "已驳回"},
                "指标口径": {
                    "闭环率": "窗口内已闭环工单数 / 符合条件工单数",
                    "贯通时延": "从巡查记录到工单完工的时长中位数（小时）",
                    "待审核建议": "status=0 的养护建议数",
                    "未完工工单": "status=0 的工单数",
                },
                "相关工具": ["calculate_metrics"],
            })

        if uri == "gl://knowledge/clauses":
            return self._json({
                "说明": "养护规范条文索引（t_knowledge_doc / t_knowledge_chunk）字段与检索约定",
                "字段": {
                    "doc_code": "规范编号",
                    "clause_no": "条号",
                    "title / content": "标题与正文",
                    "distress_types": "适用病害类型",
                    "effective_date / expire_date": "生效 / 失效日期",
                    "version": "版本号",
                },
                "病害类型枚举": ["裂缝类", "坑槽", "车辙", "松散", "沉陷", "泛油", "修补不良", "其他"],
                "检索约定": "引用必须来自 search_knowledge / search_knowledge_rag 真实返回的片段，禁止编造条号",
                "相关工具": ["search_knowledge", "search_knowledge_rag", "web_search"],
            })

        if uri == "gl://pci/indicators":
            return self._json({
                "说明": "路面状况指数 PCI（t_route_element.pci_value）口径",
                "分级": {
                    "PCI>=90": "优", "80-90": "良", "70-80": "中", "60-70": "次", "PCI<60": "差",
                },
                "薄弱单元阈值": "pci_value < 70 视为薄弱单元，query_route_health 会按 PCI 升序返回前 3 个",
                "路线汇总": "pci_avg（平均值）/ pci_min（最低值）/ distribution（分布）/ top_distress（病害 Top3）",
                "相关工具": ["query_route_health", "get_element_detail"],
            })

        if uri == "gl://agent/latest-run":
            frames = P.sessions.recent_trace(limit=P.TRACE_LIMIT)
            calls = [f for f in frames if f.get("method") == "tools/call" and f.get("direction") == "response"]
            last = calls[-1] if calls else None
            return self._json({
                "说明": "来自内存协议追踪，记录最近一次 MCP tools/call（不含口令等敏感字段）",
                "recent_frames": len(frames),
                "tool_calls": len(calls),
                "last_call": {
                    "ts": last.get("ts") if last else None,
                    "transport": last.get("transport") if last else None,
                    "session_id": last.get("session_id") if last else None,
                    "payload_preview": (last.get("payload") or "")[:600] if last else None,
                } if last else {"message": "暂无工具调用记录"},
            })

        if uri == "gl://mcp/capabilities":
            return self._json(self.describe(ctx.transport))

        m = re.fullmatch(r"gl://tools/([A-Za-z0-9_]+)", uri)
        if m:
            tool = next((t for t in MCP_TOOLS if t["name"] == m.group(1)), None)
            if not tool:
                raise P.RpcError(P.INVALID_PARAMS, f"工具 {m.group(1)} 不存在")
            return self._json(tool)

        m = re.fullmatch(r"gl://routes/(X\d{3})", uri, re.IGNORECASE)
        if m:
            code = m.group(1).upper()
            return self._json({
                "route_code": code,
                "说明": "单条路线台账字段模板（按 URI 参数生成，不含真实数据）",
                "建议": f"真实路况请用 MCP 工具 query_route_health 并传入 route_code={code}",
                "字段模板": {
                    "route_name": "", "start_stk": "", "end_stk": "",
                    "length_km": 0, "pavement_type": "", "admin_unit": "",
                },
            })

        m = re.fullmatch(r"gl://knowledge/clauses/(.+)", uri)
        if m:
            return self._json({
                "doc_code": m.group(1),
                "说明": "该规范下的条文索引结构模板（按 URI 参数生成，不含真实条文）",
                "建议": "真实条文请用 MCP 工具 search_knowledge_rag 检索",
                "clauses": [],
            })

        raise P.RpcError(P.INVALID_PARAMS, f"未知资源 URI：{uri}")

    @staticmethod
    def _json(data: Any) -> tuple[str, str]:
        return json.dumps(data, ensure_ascii=False, indent=2, default=str), "application/json"

    # ------------------------------------------------------------------
    # 提示词模板（道路运维语境）
    # ------------------------------------------------------------------
    def _get_prompt(self, params: dict) -> dict:
        name = str(params.get("name") or "")
        args = params.get("arguments") or {}
        definition = next((p for p in PROMPTS if p["name"] == name), None)
        if not definition:
            raise P.RpcError(P.INVALID_PARAMS, f"未知提示词：{name}")
        for required in (a["name"] for a in definition["arguments"] if a.get("required")):
            if not str(args.get(required) or "").strip():
                raise P.RpcError(P.INVALID_PARAMS, f"提示词 {name} 缺少必填参数 {required}")

        text = self._render_prompt(name, args)
        return {
            "description": definition["description"],
            "messages": [{"role": "user", "content": {"type": "text", "text": text}}],
            "_meta": {"arguments": args},
        }

    @staticmethod
    def _render_prompt(name: str, a: dict) -> str:
        if name == "distress-disposal":
            return (
                f"你是甘谷县道路养护处置研判助手。当前病害类型：{a.get('distress_type')}；"
                f"路线：{a.get('route_code') or '未指定'}；桩号：{a.get('stk') or '未指定'}。\n"
                "请按以下顺序工作：① 调用 query_route_health 查该路线真实 PCI 与病害 Top3；"
                "② 用 search_knowledge_rag 检索对应病害的养护规范条文（严禁编造条号）；"
                "③ 需要巡查记录时调用 query_inspections，涉及单个路段单元调用 get_element_detail；"
                "④ 涉及施工窗口时调用 query_weather / query_weather_alert / query_rain_nowcast；"
                "⑤ 综合真实数据给出处治工艺、优先级与复检建议，并标注真实引用出处。"
                "工具失败时如实说明信息不足，不得把失败说成「无病害」。"
            )
        if name == "inspection-handover":
            return (
                f"生成 {a.get('date') or '本班次'} {a.get('route_code')} 的巡查交接班风险提示：\n"
                "先查待确认巡查记录与最新路况（PCI/病害），再统计未完工工单与待审核养护建议，"
                "最后列出「遗留风险 / 需接班人复核事项 / 建议动作」三部分。所有数字必须来自工具真实返回。"
            )
        if name == "citation-audit":
            return (
                "你是引用审查员。请逐条核对下面回答中出现的规范名称与条号是否确有检索依据，"
                "指出无依据、张冠李戴或推断过度之处，并给出「通过 / 需补证 / 不通过」结论。\n"
                f"【原始提问】{a.get('question')}\n【待核查回答】{a.get('answer')}"
            )
        return (
            "你是 MCP 工具规划员。请先判断下面的问题需要哪些 MCP 工具，给出调用顺序与依赖，"
            "不要直接作答，也不要编造数据。\n"
            f"【问题】{a.get('question')}\n"
            f"【可用工具】{', '.join(MCP_TOOL_NAMES)}"
        )

    @staticmethod
    def _complete(params: dict) -> dict:
        argument = params.get("argument") or {}
        ref = params.get("ref") or {}
        name = argument.get("name") or ref.get("type") or ""
        partial = str(argument.get("value") or "").lower()
        candidates = COMPLETION_VALUES.get(name)
        if candidates is None:
            candidates = [v for group in COMPLETION_VALUES.values() for v in group]
        values = [c for c in candidates if partial in c.lower()][:20]
        return {"completion": {"values": values, "total": len(values), "hasMore": False}}


server = MCPServer()
