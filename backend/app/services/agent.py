"""Agent：工具注册、任务规划（LLM 或本地规则）、多步执行与运行记录。

工具均为只读，遵守用户角色权限；执行过程写入 t_agent_run/t_agent_step，
可查询、可核对。未配置大模型时使用本地规则规划器，仍能完成依赖型多步任务。
"""
from __future__ import annotations

import json
import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import LLMConfig, settings
from app.core.db import SessionLocal
from app.core.errors import BizError, CODE_FORBIDDEN
from app.models.entities import (
    AgentRun,
    AgentStep,
    InspectionItem,
    InspectionRecord,
    MaintenancePlan,
    Route,
    RouteElement,
    User,
    WorkOrder,
)
from app.services import knowledge, llm, pci, workorder

logger = logging.getLogger("agent")
ROUTE_RE = re.compile(r"(X\d{3})", re.IGNORECASE)
MAX_OUTPUT_CHARS = 3000


# ---------------- 工具实现 ----------------
def _tool_search_knowledge(db: Session, args: dict) -> dict:
    query = str(args.get("query") or "").strip()
    if not query:
        raise BizError(4000, "参数 query 不能为空", 400)
    top_k = min(max(int(args.get("top_k") or 5), 1), 10)
    distress = args.get("distress_type")
    hits = knowledge.search(db, query, top_k, distress)
    return {
        "query": query,
        "count": len(hits),
        "hits": hits,
        "below_threshold": [h for h in hits if h["score"] < settings.rag_min_score],
    }


def _tool_search_knowledge_rag(db: Session, args: dict, cfg=None) -> dict:
    """Agentic RAG 增强版检索：检索后自动评估召回质量，必要时改写关键词再查一轮。"""
    query = str(args.get("query") or "").strip()
    if not query:
        raise BizError(4000, "参数 query 不能为空", 400)
    top_k = min(max(int(args.get("top_k") or 5), 1), 10)
    distress = args.get("distress_type")
    rewritten_applied = None
    hits = knowledge.search(db, query, top_k, distress)
    eval_result = knowledge.evaluate_recall(query, hits)
    if cfg and llm.available(cfg):
        hits = knowledge.llm_rerank(db, query, hits, cfg=cfg, top_n=top_k)
    if eval_result["quality"] == "poor":
        rewritten = knowledge.rewrite_query(query)
        if rewritten != query:
            extra = knowledge.search(db, rewritten, top_k=max(2, top_k // 2), distress_type=distress)
            merged = {h["chunk_no"]: h for h in hits}
            for h in extra:
                k = h["chunk_no"]
                if k not in merged or h["score"] > merged[k]["score"]:
                    merged[k] = h
            hits = sorted(
                merged.values(),
                key=lambda h: h.get("rerank_score", h.get("score", 0)),
                reverse=True,
            )[:top_k]
            eval_result = knowledge.evaluate_recall(query, hits)
            rewritten_applied = rewritten
    return {
        "query": query,
        "rewritten": rewritten_applied,
        "count": len(hits),
        "hits": hits,
        "recall_quality": eval_result["quality"],
        "need_more": eval_result["need_more"],
        "recall_metrics": eval_result["rule_metrics"],
        "suggestion": eval_result["suggestion"],
    }


def _tool_search_knowledge_rag_actor(db: Session, args: dict) -> dict:
    """TOOLS 适配层：注入当前默认服务商（模型服务管理页配置）作为重排模型。"""
    from app.core.db import SessionLocal
    from app.services import platform as platform_service

    with SessionLocal() as pdb:
        cfg = platform_service.resolve_llm(pdb, "agent")
    return _tool_search_knowledge_rag(db, args, cfg=cfg)


def _tool_route_health(db: Session, args: dict) -> dict:
    route_code = args.get("route_code")
    if route_code and not ROUTE_RE.fullmatch(str(route_code)):
        raise BizError(4000, "route_code 必须形如 X101", 400)
    codes = [route_code] if route_code else [
        row.route_code for row in db.scalars(select(Route).where(Route.is_deleted == 0))
    ]
    if route_code and not db.scalar(select(Route).where(Route.route_code == route_code)):
        raise BizError(4004, f"路线 {route_code} 不存在", 404)
    results = []
    for code in codes:
        overview = pci.route_overview(db, code)
        weak = list(
            db.scalars(
                select(RouteElement)
                .where(
                    RouteElement.route_code == code,
                    RouteElement.component_type == "PAVEMENT",
                    RouteElement.pci_value.isnot(None),
                    RouteElement.pci_value < 70,
                )
                .order_by(RouteElement.pci_value)
                .limit(3)
            )
        )
        results.append(
            {
                "route_code": code,
                "route_name": overview["route"],
                "pci_avg": overview["pci_avg"],
                "pci_min": overview["pci_min"],
                "pavement_units": overview["pavement_units"],
                "distribution": overview["distribution"],
                "top_distress": pci.top_distress(db, code),
                "weak_elements": [
                    {"element_id": item.element_id, "pci": float(item.pci_value or 0)} for item in weak
                ],
                "pending_records": int(
                    db.scalar(
                        select(func.count()).select_from(InspectionRecord).where(
                            InspectionRecord.route_code == code,
                            InspectionRecord.status.in_([0, 1]),
                            InspectionRecord.is_deleted == 0,
                        )
                    ) or 0
                ),
            }
        )
    return {"routes": results}


def _tool_inspections(db: Session, args: dict) -> dict:
    route_code = args.get("route_code")
    status = args.get("status")
    limit = min(max(int(args.get("limit") or 5), 1), 20)
    stmt = select(InspectionRecord).where(InspectionRecord.is_deleted == 0)
    if route_code:
        if not ROUTE_RE.fullmatch(str(route_code)):
            raise BizError(4000, "route_code 必须形如 X101", 400)
        stmt = stmt.where(InspectionRecord.route_code == route_code)
    if status is not None:
        try:
            stmt = stmt.where(InspectionRecord.status == int(status))
        except (TypeError, ValueError) as exc:
            raise BizError(4000, "status 必须为 0/1/2/3", 400) from exc
    rows = list(db.scalars(stmt.order_by(InspectionRecord.inspect_time.desc()).limit(limit)))
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    return {
        "total": total,
        "count": len(rows),
        "records": [
            {
                "record_id": row.record_id,
                "route_code": row.route_code,
                "stk_raw": row.stk_raw,
                "status": row.status,
                "need_manual": row.need_manual,
                "confidence": float(row.confidence) if row.confidence is not None else None,
                "inspect_time": row.inspect_time.strftime("%Y-%m-%d %H:%M:%S"),
            }
            for row in rows
        ],
    }


def _tool_element_detail(db: Session, args: dict) -> dict:
    element_id = str(args.get("element_id") or "").strip()
    if not element_id:
        raise BizError(4000, "参数 element_id 不能为空", 400)
    element = db.scalar(select(RouteElement).where(RouteElement.element_id == element_id, RouteElement.is_deleted == 0))
    if not element:
        raise BizError(4004, f"路段单元 {element_id} 不存在", 404)
    item_count = int(
        db.scalar(
            select(func.count()).select_from(InspectionItem).where(InspectionItem.element_id == element_id)
        ) or 0
    )
    order_count = int(
        db.scalar(
            select(func.count()).select_from(WorkOrder).where(WorkOrder.element_id == element_id)
        ) or 0
    )
    return {
        "element_id": element.element_id,
        "route_code": element.route_code,
        "stk_range": f"{element.start_stk}-{element.end_stk}",
        "component_type": element.component_type,
        "pci": float(element.pci_value) if element.pci_value is not None else None,
        "distress_items": item_count,
        "work_orders": order_count,
    }


def _tool_metrics(db: Session, args: dict) -> dict:
    window = min(max(int(args.get("window_days") or 30), 1), 365)
    metrics = workorder.loop_metrics(db, window)
    pending_plans = int(
        db.scalar(select(func.count()).select_from(MaintenancePlan).where(MaintenancePlan.status == 0)) or 0
    )
    open_orders = int(
        db.scalar(select(func.count()).select_from(WorkOrder).where(WorkOrder.status == 0)) or 0
    )
    return {
        "metrics": metrics,
        "pending_plans": pending_plans,
        "open_orders": open_orders,
    }


TOOLS: dict[str, dict] = {
    "search_knowledge": {
        "description": "检索规范条文与已上传资料，返回片段、来源、条款号和相关度分数（基础单次检索）",
        "parameters": {
            "query": "检索关键词/问题",
            "distress_type": "可选：裂缝类/坑槽/车辙/松散/沉陷/泛油/修补不良/其他",
            "top_k": "可选：返回条数 1-10，默认 5",
        },
        "roles": {"admin", "technician", "approver", "viewer"},
        "func": _tool_search_knowledge,
    },
    "search_knowledge_rag": {
        "description": (
            "Agentic RAG 增强版检索：检索后自动评估召回质量，必要时改写关键词再查一轮。"
            "返回 recall_quality(good/ok/poor) 和 need_more 字段，帮你判断是否需要继续检索。"
            "涉及规范依据、处置建议的复杂问题优先用这个。"
        ),
        "parameters": {
            "query": "检索关键词/问题",
            "distress_type": "可选：裂缝类/坑槽/车辙/松散/沉陷/泛油/修补不良/其他",
            "top_k": "可选：返回条数 1-10，默认 5",
        },
        "roles": {"admin", "technician", "approver", "viewer"},
        "func": _tool_search_knowledge_rag_actor,
    },
    "query_route_health": {
        "description": "查询县道路况：平均 PCI、PCI 分布、薄弱单元、病害 Top3、待处理记录数",
        "parameters": {"route_code": "可选：X101 形式，缺省查询全部路线"},
        "roles": {"admin", "technician", "approver", "viewer"},
        "func": _tool_route_health,
    },
    "query_inspections": {
        "description": "查询巡查记录（只限技术员、股长与管理员）",
        "parameters": {"route_code": "可选", "status": "可选 0/1/2/3", "limit": "可选 1-20"},
        "roles": {"admin", "technician", "approver"},
        "func": _tool_inspections,
    },
    "get_element_detail": {
        "description": "查询单个路段单元（500m）的桩号、PCI、病害与工单数量",
        "parameters": {"element_id": "统一编码，如 X101-K12+000-K12+500-PV-025"},
        "roles": {"admin", "technician", "approver", "viewer"},
        "func": _tool_element_detail,
    },
    "calculate_metrics": {
        "description": "计算闭环率、贯通时延、待审核建议与未完工工单（只限股长/管理员）",
        "parameters": {"window_days": "可选统计窗口天数，默认30"},
        "roles": {"admin", "approver"},
        "func": _tool_metrics,
    },
}


# 给模型看的 JSON Schema：类型/范围写清楚，模型才能生成可直接执行、可校验的参数
_PARAM_SCHEMAS: dict[str, dict] = {
    "search_knowledge": {
        "query": {"type": "string", "description": "检索关键词或问题，建议包含病害类型与处置动作"},
        "distress_type": {
            "type": "string",
            "description": "可选病害类型",
            "enum": ["裂缝类", "坑槽", "车辙", "松散", "沉陷", "泛油", "修补不良", "其他"],
        },
        "top_k": {"type": "integer", "description": "返回条数，默认 5", "minimum": 1, "maximum": 10},
    },
    "search_knowledge_rag": {
        "query": {"type": "string", "description": "检索关键词或问题，建议包含病害类型与处置动作"},
        "distress_type": {
            "type": "string",
            "description": "可选病害类型",
            "enum": ["裂缝类", "坑槽", "车辙", "松散", "沉陷", "泛油", "修补不良", "其他"],
        },
        "top_k": {"type": "integer", "description": "返回条数，默认 5", "minimum": 1, "maximum": 10},
    },
    "query_route_health": {
        "route_code": {"type": "string", "description": "路线编码，形如 X101；不填则查询全部路线"},
    },
    "query_inspections": {
        "route_code": {"type": "string", "description": "可选路线编码，形如 X101"},
        "status": {"type": "integer", "description": "可选状态：0 待确认 / 1 已确认 / 2 已派工 / 3 已驳回", "minimum": 0, "maximum": 3},
        "limit": {"type": "integer", "description": "返回条数，默认 5", "minimum": 1, "maximum": 20},
    },
    "get_element_detail": {
        "element_id": {
            "type": "string",
            "description": "路段单元编码，形如 X101-K12+000-K12+500-PV-025",
            "required": True,
        },
    },
    "calculate_metrics": {
        "window_days": {"type": "integer", "description": "统计窗口天数，默认 30", "minimum": 1, "maximum": 365},
    },
}


def _tool_specs_for_llm(role: str | None = None, exclude: set[str] | None = None) -> list[dict]:
    specs = []
    for name, meta in TOOLS.items():
        # 只把当前用户有权调用的工具交给模型：否则模型可能选中无权工具，
        # 白白消耗一步（返回 403），也会让模型误以为该能力可用。
        if role and (meta["roles"] is None or role not in meta["roles"]):
            continue
        if exclude and name in exclude:
            continue
        schema = _PARAM_SCHEMAS.get(name) or {
            key: {"type": "string", "description": desc} for key, desc in meta["parameters"].items()
        }
        properties = {}
        required = []
        for key, value in schema.items():
            item = {k: v for k, v in value.items() if k != "required"}
            properties[key] = item
            if value.get("required"):
                required.append(key)
        specs.append(
            {
                "type": "function",
                "function": {
                    "name": name,
                    "description": meta["description"],
                    "parameters": {"type": "object", "properties": properties, "required": required},
                },
            }
        )
    return specs


def _coerce(args: dict) -> dict:
    clean = {}
    for key, value in (args or {}).items():
        if value is None or value == "":
            continue
        if key in {"top_k", "limit", "status", "window_days"}:
            try:
                clean[key] = int(value)
            except (TypeError, ValueError):
                raise BizError(4000, f"参数 {key} 必须为整数", 400)
        else:
            clean[key] = str(value).strip()
    return clean


def execute_tool(name: str, args: dict, actor_id: int) -> dict:
    """在独立会话中执行工具（支持超时），返回结构化结果。"""
    meta = TOOLS.get(name)
    if not meta:
        raise BizError(4000, f"未知工具 {name}", 400)
    if meta["roles"] is None:
        raise BizError(CODE_FORBIDDEN, "该工具未授权", 403)
    with SessionLocal() as db:
        user = db.get(User, actor_id)
        if not user or user.status != 1:
            raise BizError(401, "用户不存在或已禁用", 401)
        if user.role not in meta["roles"]:
            raise BizError(CODE_FORBIDDEN, f"角色 {user.role} 无权调用工具 {name}", 403)
        output = meta["func"](db, _coerce(args))
    # 工具返回值可能含 date/datetime，统一转成 JSON 安全结构后再返回，
    # 既用于最终答复，也用于写入 t_agent_step.tool_output(JSON)。
    text = json.dumps(output, ensure_ascii=False, default=str)
    if len(text) > MAX_OUTPUT_CHARS:
        record = {"truncated": True, "preview": text[:MAX_OUTPUT_CHARS]}
        # 截断只该影响给模型看的上下文长度，不能把引用来源一起丢掉：
        # 命中结果过长时额外保留精简 hits，保证 citations 仍可生成。
        hits = output.get("hits") if isinstance(output, dict) else None
        if hits:
            record["query"] = output.get("query")
            record["count"] = output.get("count")
            record["hits"] = [
                {
                    "chunk_no": hit.get("chunk_no"),
                    "source_name": hit.get("source_name"),
                    "doc_code": hit.get("doc_code"),
                    "clause_no": hit.get("clause_no"),
                    "score": hit.get("score"),
                    "content": (hit.get("content") or "")[:200],
                }
                for hit in hits[:8]
            ]
        return record
    return json.loads(text)


# ---------------- 规划器 ----------------
def _local_plan(query: str, role: str | None = None) -> list[dict]:
    """规则规划器：根据意图选择工具；复合任务生成依赖型多步计划。"""
    route_match = ROUTE_RE.search(query)
    route_code = route_match.group(1).upper() if route_match else None
    element_match = re.search(r"(X\d{3}-K\d+\+\d+-K\d+\+\d+-[A-Z]{2}-\d{3})", query)
    steps: list[dict] = []

    wants_record = any(word in query for word in ["巡查", "记录", "待确认", "待处理", "上报"])
    wants_health = any(word in query for word in ["路况", "PCI", "pci", "病害", "风险", "路段", "路线", "薄弱"])
    wants_knowledge = any(word in query for word in ["规范", "条文", "标准", "依据", "处置", "怎么修", "建议", "如何"])
    wants_metrics = any(word in query for word in ["闭环", "时延", "指标", "统计", "工单", "月报", "完成率"])

    if element_match:
        steps.append({"tool": "get_element_detail", "args": {"element_id": element_match.group(1)}})
    if wants_metrics and not wants_health:
        steps.append({"tool": "calculate_metrics", "args": {"window_days": 30}})
    if wants_health or (route_code and not wants_record and not wants_metrics):
        steps.append({"tool": "query_route_health", "args": {"route_code": route_code} if route_code else {}})
    if wants_record:
        steps.append({"tool": "query_inspections", "args": {"route_code": route_code, "limit": 5} if route_code else {"limit": 5}})
    if wants_metrics and wants_health:
        steps.append({"tool": "calculate_metrics", "args": {"window_days": 30}})
    if wants_knowledge or not steps:
        steps.append(
            {
                "tool": "search_knowledge",
                "args": {"query": query[:400], "top_k": 5},
                "depends_on": "top_distress",
            }
        )
    if role:
        # 规则规划同样遵守角色授权：无权工具直接不排入计划，
        # 而不是排进去再被 execute_tool 拒绝、让整次运行降级为“部分失败”。
        steps = [
            step
            for step in steps
            if TOOLS.get(step["tool"], {}).get("roles") and role in TOOLS[step["tool"]]["roles"]
        ]
    if not steps:
        # 兜底：所有角色都可用的检索工具，避免计划被清空后没有任何可执行动作
        steps = [{"tool": "search_knowledge", "args": {"query": query[:400], "top_k": 5}}]
    return steps[: settings.agent_max_steps]


def _route_health_to_knowledge(args: dict, previous: list[dict]) -> dict:
    """第二步依赖：用上一步病害 Top1 作为检索词。"""
    health = None
    for output in previous:
        if isinstance(output, dict) and output.get("routes"):
            health = output["routes"][0]
            break
    if not health:
        return {"query": "路面病害 养护 处置", "top_k": 5}
    top = (health.get("top_distress") or [{}])[0].get("type") or "路面病害"
    code = health.get("route_code") or ""
    return {"query": f"{code} {top} 养护 处置", "distress_type": top, "top_k": 5}


def _compose_answer(query: str, steps: list[dict], planner: str) -> tuple[str, list[dict], int]:
    citations: list[dict] = []
    lines: list[str] = [] if not planner.startswith("local") else [f"已按任务拆解执行（规划器：本地规则）："]
    ok_count = 0
    failed = 0
    # 模型可能重复查询同一路线；摘要只保留最后一次成功结果，避免答案重复
    last_route = max(
        (index for index, step in enumerate(steps) if step["tool"] == "query_route_health" and step["status"] == 0),
        default=-1,
    )
    for index, step in enumerate(steps):
        if step["status"] == 0:
            ok_count += 1
            name, output = step["tool"], step.get("output") or {}
            if name == "search_knowledge":
                hits = output.get("hits") or []
                if not hits:
                    lines.append("· 知识检索：未命中相关片段，现有资料不足以给出依据。")
                for hit in hits[:3]:
                    citations.append(
                        {
                            "source": hit["source_name"],
                            "doc_code": hit.get("doc_code"),
                            "clause_no": hit.get("clause_no"),
                            "score": hit["score"],
                            "chunk_no": hit["chunk_no"],
                            "quote": hit["content"][:120],
                        }
                    )
                    lines.append(f"· 依据 [{len(citations)}] {hit['source_name']}：{hit['content'][:160]}")
            elif name == "query_route_health":
                if index != last_route:
                    continue
                for route in output.get("routes", []):
                    top = "、".join(f"{d['type']}({d['count']})" for d in route.get("top_distress", [])[:3]) or "无"
                    lines.append(
                        f"· {route['route_code']} {route['route_name']}：平均 PCI {route['pci_avg']}，"
                        f"最低 {route['pci_min']}，病害 Top3：{top}，待处理记录 {route['pending_records']} 条。"
                    )
                    weak = route.get("weak_elements") or []
                    if weak:
                        lines.append(
                            "  薄弱单元：" + "；".join(f"{w['element_id']} PCI {w['pci']}" for w in weak)
                        )
            elif name == "query_inspections":
                lines.append(
                    f"· 巡查记录：匹配 {output.get('total', 0)} 条，展示 {output.get('count', 0)} 条。"
                )
                for row in (output.get("records") or [])[:3]:
                    lines.append(
                        f"  {row['record_id']}（{row['route_code']}，状态 {row['status']}，置信度 {row['confidence']}）"
                    )
            elif name == "calculate_metrics":
                metrics = output.get("metrics") or {}
                lines.append(
                    f"· 闭环率 {metrics.get('loop_rate_percent')}%（{metrics.get('finished_count')}/"
                    f"{metrics.get('eligible_count')}），贯通时延中位数 {metrics.get('lead_time_hours')} 小时，"
                    f"待审核建议 {output.get('pending_plans')} 条，未完工工单 {output.get('open_orders')} 条。"
                )
            elif name == "get_element_detail":
                lines.append(
                    f"· {output.get('element_id')}：桩号 {output.get('stk_range')}，PCI {output.get('pci')}，"
                    f"历史病害 {output.get('distress_items')} 条，工单 {output.get('work_orders')} 条。"
                )
        else:
            failed += 1
            lines.append(f"· 工具 {step['tool']} 执行失败：{step.get('error') or '未知错误'}，未将其结果计入结论。")

    status = 0 if failed == 0 else (1 if ok_count == 0 else 2)
    if failed:
        lines.append("说明：存在失败步骤，结论只基于成功工具的真实返回，不替代失败结果。")
    if not steps:
        lines.append("未能为该任务生成可执行步骤。")
    return "\n".join(lines), citations, status


def _execute_step(index: int, tool_name: str, args: dict, actor_id: int) -> dict:
    """执行单个工具：独立线程 + 单工具超时；失败只记录，不抛出到整个运行。"""
    tool_started = time.perf_counter()
    pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="agent-tool")
    try:
        future = pool.submit(execute_tool, tool_name, args, actor_id)
        try:
            output = future.result(timeout=settings.agent_tool_timeout)
            return {
                "step_index": index,
                "tool": tool_name,
                "args": args,
                "status": 0,
                "output": output,
                "latency_ms": int((time.perf_counter() - tool_started) * 1000),
            }
        except FutureTimeout:
            future.cancel()
            return {
                "step_index": index,
                "tool": tool_name,
                "args": args,
                "status": 1,
                "output": None,
                "latency_ms": int((time.perf_counter() - tool_started) * 1000),
                "error": f"工具执行超时（>{settings.agent_tool_timeout}s）",
            }
        except BizError as exc:
            return {
                "step_index": index,
                "tool": tool_name,
                "args": args,
                "status": 2 if exc.code == CODE_FORBIDDEN else 1,
                "output": None,
                "latency_ms": int((time.perf_counter() - tool_started) * 1000),
                "error": exc.message,
            }
        except Exception as exc:  # noqa: BLE001 - 工具失败必须记录，不能中断整个运行
            return {
                "step_index": index,
                "tool": tool_name,
                "args": args,
                "status": 1,
                "output": None,
                "latency_ms": int((time.perf_counter() - tool_started) * 1000),
                "error": f"工具异常：{exc}",
            }
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def _run_steps(steps: list[dict], actor_id: int) -> tuple[list[dict], str, bool]:
    """顺序执行本地规则计划，支持总超时与最大步数。返回执行明细、终止原因、是否超时终止。"""
    started = time.perf_counter()
    executed: list[dict] = []
    previous_outputs: list[dict] = []
    for index, step in enumerate(steps[: settings.agent_max_steps], start=1):
        if time.perf_counter() - started > settings.agent_total_timeout:
            return executed, f"达到总超时 {settings.agent_total_timeout}s，已停止", True
        args = step.get("args") or {}
        if step.get("depends_on") == "top_distress":
            args = _route_health_to_knowledge(args, previous_outputs)
        record = _execute_step(index, step["tool"], args, actor_id)
        if record["status"] == 0:
            previous_outputs.append(record["output"])
        executed.append(record)
    return executed, "正常结束", False


TOOL_HINTS = {
    "query_route_health": "路况/PCI/病害/路线健康",
    "query_inspections": "巡查记录/上报待处理",
    "get_element_detail": "路段单元详情",
    "calculate_metrics": "闭环率/工单指标/统计",
    "search_knowledge_rag": "规范条文/处置依据/技术标准（Agentic RAG 增强版，优先使用）",
    "search_knowledge": "简单单次检索（不需要迭代）",
}

SYSTEM_PROMPT_TEMPLATE = (
    "你是甘谷县道路智慧运维平台的智能助手（Agentic RAG 增强模式），只能通过工具获取事实，禁止编造数据或条文号。\n"
    "\n"
    "【当前账号角色】{role}\n"
    "【可用工具】\n"
    "{tool_lines}\n"
    "\n"
    "{scope_note}"
    "【Agentic RAG 工作流】处理涉及规范依据的问题时：\n"
    "1. 先用 search_knowledge_rag 检索，观察返回的 recall_quality 和 need_more\n"
    "2. recall_quality=poor 时，改写关键词（补病害类型或规范编号）再检索\n"
    "3. 同时涉及路况数据 → 先 query_route_health 拿病害类型，再 search_knowledge_rag 查处治规范\n"
    "\n"
    "【协同示例】用户问'X101 裂缝怎么处理' → query_route_health(X101) 拿 top_distress → search_knowledge_rag('X101 裂缝处治规范', distress_type='裂缝类') → 综合作答\n"
    "\n"
    "【约束】只能调用上面列出的工具，列表之外的名称一律视为不存在；参数错误或权限不足修正后重试或停止；"
    "最终回答不超过 200 字，先结论再关键数据，引用注明来源。"
)


def _system_prompt(role: str | None) -> str:
    """按角色生成系统提示词：提示词与 tool specs 必须同时裁剪，
    否则模型会照着提示词去调用已经下线的工具，白跑一步再收到 403。"""
    allowed = [
        name
        for name, meta in TOOLS.items()
        if name in TOOL_HINTS and (not role or (meta["roles"] and role in meta["roles"]))
    ]
    tool_lines = "\n".join(f"- {TOOL_HINTS[name]} → {name}" for name in allowed) or "- 无可用工具"
    denied = [name for name in TOOL_HINTS if name not in allowed]
    scope_note = (
        f"【权限说明】{role} 角色无权使用 {'、'.join(denied)}；用户问到相关指标或记录时，"
        "直接说明需要技术员及以上权限，不要调用工具，也不要凭印象给数字。\n\n"
        if denied
        else ""
    )
    return SYSTEM_PROMPT_TEMPLATE.format(role=role or "未知", tool_lines=tool_lines, scope_note=scope_note)


# 兼容旧引用：默认（不限定角色）提示词
SYSTEM_PROMPT = _system_prompt(None)

SUMMARY_PROMPT = (
    "基于以上全部工具真实返回，用中文给出不超过 200 字的最终回答：先结论，再关键数据；"
    "引用必须来自 search_knowledge 返回并标注来源；工具未返回的信息不要补充。"
)

EMPTY_RETRY_PROMPT = (
    "你上一条回复是空的。请直接基于前文已获得的工具结果，用中文给出完整结论；"
    "如信息不足，请说明缺少什么，不要返回空内容。"
)


def _compose_fallback_answer(steps: list[dict]) -> str:
    """模型连续返回空内容时的兜底：用已检索到的片段拼装可读回答，保证有输出。"""
    citations = _collect_citations(steps)
    if not citations:
        return "本次未能生成回答，也未检索到相关资料。请重试，或补充资料后再提问。"
    lines = ["根据已检索到的资料，整理如下："]
    for index, cite in enumerate(citations[:3], 1):
        lines.append(f"{index}. {cite['quote']}……")
        lines.append(f"   ——《{cite['source']}》")
    lines.append("以上为知识库原文摘录，请结合原始资料核对。")
    return "\n".join(lines)


NUDGE_PROMPT = (
    "你刚才没有调用 search_knowledge 就直接回答了，这不符合要求。"
    "涉及规范条文或处置依据时，必须先调用 search_knowledge 获取真实片段，再基于片段作答。"
    "现在只输出 search_knowledge 工具调用，不要输出文字回答；参数可用上一步结果中的病害类型。"
)


def _needs_evidence(query: str, content: str, steps: list[dict]) -> bool:
    """任务本身要求规范依据、但模型未检索就想直接作答时，纠错一次再检索。

    只看任务意图（不看回答措辞），避免把“路况查询”的正常回答误判为需要补检索。
    """
    if not content:
        return False
    knowledge_tools = {"search_knowledge", "search_knowledge_rag"}
    if any(step["tool"] in knowledge_tools and step["status"] == 0 for step in steps):
        return False
    markers = ("规范", "条文", "条款", "标准", "依据", "处置", "怎么修", "如何", "要求")
    return any(marker in query for marker in markers)


def _tool_context(name: str, output: Any) -> Any:
    """给模型回填“精简版”工具结果：保留决策所需字段，避免上下文过长拖慢生成。"""
    if not isinstance(output, dict):
        return output
    if name == "query_route_health":
        return {
            "routes": [
                {
                    "route_code": route.get("route_code"),
                    "route_name": route.get("route_name"),
                    "pci_avg": route.get("pci_avg"),
                    "pci_min": route.get("pci_min"),
                    "top_distress": (route.get("top_distress") or [])[:3],
                    "weak_elements": (route.get("weak_elements") or [])[:2],
                    "pending_records": route.get("pending_records"),
                }
                for route in output.get("routes") or []
            ]
        }
    if name == "search_knowledge":
        return {
            "query": output.get("query"),
            "count": output.get("count"),
            "hits": [
                {
                    "source_name": hit.get("source_name"),
                    "clause_no": hit.get("clause_no"),
                    "score": hit.get("score"),
                    "content": (hit.get("content") or "")[:260],
                }
                for hit in (output.get("hits") or [])[:3]
            ],
        }
    if name == "search_knowledge_rag":
        return {
            "query": output.get("query"),
            "rewritten": output.get("rewritten"),
            "count": output.get("count"),
            "recall_quality": output.get("recall_quality"),
            "need_more": output.get("need_more"),
            "suggestion": output.get("suggestion"),
            "hits": [
                {
                    "source_name": hit.get("source_name"),
                    "clause_no": hit.get("clause_no"),
                    "score": hit.get("score"),
                    "content": (hit.get("content") or "")[:260],
                }
                for hit in (output.get("hits") or [])[:3]
            ],
        }
    if name == "query_inspections":
        return {
            "total": output.get("total"),
            "records": (output.get("records") or [])[:3],
        }
    return output


def _collect_citations(steps: list[dict]) -> list[dict]:
    knowledge_tools = {"search_knowledge", "search_knowledge_rag"}
    citations: list[dict] = []
    seen_chunks: set = set()
    for step in steps:
        if step["status"] != 0 or step["tool"] not in knowledge_tools:
            continue
        for hit in (step.get("output") or {}).get("hits") or []:
            if hit.get("chunk_no") in seen_chunks:
                continue
            seen_chunks.add(hit.get("chunk_no"))
            citations.append(
                {
                    "source": hit["source_name"],
                    "doc_code": hit.get("doc_code"),
                    "clause_no": hit.get("clause_no"),
                    "score": hit["score"],
                    "chunk_no": hit["chunk_no"],
                    "quote": hit["content"][:120],
                    "content": hit["content"],
                }
            )
    return citations


def _status_from_steps(steps: list[dict]) -> int:
    if not steps:
        return 0
    ok = sum(1 for step in steps if step["status"] == 0)
    if ok == len(steps):
        return 0
    return 2 if ok else 1


def _run_llm_loop(
    query: str,
    actor: User,
    max_steps: int,
    cfg: LLMConfig,
    source_label: str,
    exclude_tools: set[str] | None = None,
) -> dict:
    """真实 function calling 循环：模型选工具 → 执行 → 结果回填 → 模型决定下一步。

    - cfg 决定本次使用的模型链路（模型服务管理的默认服务商 / .env 主链路 / 降级 Ollama）；
    - 每轮模型可返回多个 tool_calls，按序执行并写入运行记录（含真实耗时）；
    - 工具参数错误 / 权限不足会作为 tool 消息回填，模型可据此纠正或终止；
    - 模型未检索却引用规范时追加一次纠错提示，强制补检索；
    - 单次调用超过 cfg.timeout 或整体超过 AGENT_LLM_TOTAL_TIMEOUT_SECONDS 即结束，
      返回 model_failed=True，由上层切换到下一条链路（Ollama → 规则），绝不阻塞请求。
    """
    started = time.perf_counter()
    budget = max(settings.agent_llm_total_timeout, 1)
    specs = _tool_specs_for_llm(actor.role, exclude=exclude_tools)
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": _system_prompt(actor.role)},
        {"role": "user", "content": query},
    ]
    steps: list[dict] = []
    answer = ""
    citations: list[dict] = []
    status = 1
    error_message: str | None = None
    model_failed = False
    nudges = 0
    empty_retries = 0
    auto_retrievals = 0
    model_calls = 0
    model_ms = 0
    stop_reason = "正常结束"
    seen_calls: set[tuple[str, str]] = set()

    for _round in range(1, max_steps + 1):
        remaining = budget - (time.perf_counter() - started)
        if remaining <= 2:
            stop_reason = f"模型规划整体预算 {budget}s 已用尽"
            break
        call_timeout = min(float(cfg.timeout), remaining)
        call_started = time.perf_counter()
        response = llm.chat(cfg, messages, tools=specs, temperature=0, timeout=call_timeout)
        model_calls += 1
        call_elapsed = int((time.perf_counter() - call_started) * 1000)
        model_ms += call_elapsed
        if not response:
            model_failed = True
            error_message = (
                f"{cfg.model} 单次调用超过 {int(call_timeout)}s 或不可达，"
                f"已按降级顺序切换下一条链路"
            )
            stop_reason = error_message
            break

        message = (response.get("choices") or [{}])[0].get("message") or {}
        tool_calls = message.get("tool_calls") or []
        content = (message.get("content") or "").strip()
        logger.info(
            "agent 第 %s 轮模型决策：%sms，tool_calls=%s，content_len=%s",
            _round,
            call_elapsed,
            [((call.get("function") or {}).get("name")) for call in tool_calls],
            len(content),
        )

        if not tool_calls:
            # no_rag 模式：用户明确关闭知识检索，不触发纠错/补检索逻辑
            needs = content and not exclude_tools and _needs_evidence(query, content, steps)
            if needs and nudges == 0:
                # 纠错提示：不把未经检索的回答写入上下文，避免模型重复上一段回答
                messages.append({"role": "user", "content": NUDGE_PROMPT})
                nudges += 1
                continue
            if needs and nudges == 1 and len(steps) < max_steps:
                # 模型无视纠错仍不检索：系统按上一步病害类型补一次检索，再让模型基于真实片段作答
                previous = [step["output"] for step in steps if step["status"] == 0]
                args = _route_health_to_knowledge({}, previous)
                record = _execute_step(len(steps) + 1, "search_knowledge", args, actor.id)
                steps.append(record)
                auto_retrievals += 1
                logger.info("agent 模型未补检索，系统按上一步病害类型补检索：%s", args)
                # 补齐合法的 assistant(tool_calls) + tool 消息，保证对话结构完整
                messages.append(
                    {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": [
                            {
                                "id": "auto_retrieval",
                                "type": "function",
                                "function": {
                                    "name": "search_knowledge",
                                    "arguments": json.dumps(args, ensure_ascii=False),
                                },
                            }
                        ],
                    }
                )
                payload = (
                    _tool_context("search_knowledge", record["output"])
                    if record["status"] == 0
                    else {"error": record.get("error")}
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_name": "search_knowledge",
                        "content": json.dumps(payload, ensure_ascii=False, default=str)[:MAX_OUTPUT_CHARS],
                    }
                )
                nudges += 1
                continue
            if not (content or "").strip():
                # 模型偶发返回空内容（长上下文 / 工具结果过长时更容易出现）：
                # 先提示重答一次，仍为空则用已检索片段拼装，避免前端出现空白气泡。
                if empty_retries == 0:
                    logger.warning("agent 模型返回空回答，提示重答一次")
                    messages.append({"role": "user", "content": EMPTY_RETRY_PROMPT})
                    empty_retries += 1
                    continue
                logger.warning("agent 模型连续返回空回答，改用检索片段拼装")
                answer = _compose_fallback_answer(steps)
                stop_reason = "模型返回空回答，已按检索片段拼装"
                break
            answer = content
            break

        messages.append({"role": "assistant", "content": content or "", "tool_calls": tool_calls})
        aborted = False
        for call in tool_calls:
            if len(steps) >= max_steps:
                stop_reason = f"已达到最大步数 {max_steps}"
                aborted = True
                break
            if time.perf_counter() - started > budget:
                stop_reason = f"模型规划整体预算 {budget}s 已用尽"
                aborted = True
                break
            function = call.get("function") or {}
            name = str(function.get("name") or "").strip()
            raw_args = function.get("arguments")
            args: dict = {}
            parse_error = None
            if isinstance(raw_args, dict):
                args = raw_args
            else:
                try:
                    args = json.loads(raw_args or "{}")
                    if not isinstance(args, dict):
                        raise ValueError("arguments 不是对象")
                except (json.JSONDecodeError, TypeError, ValueError):
                    parse_error = "模型生成的参数不是合法 JSON 对象"

            if parse_error:
                record = {
                    "step_index": len(steps) + 1,
                    "tool": name or "(未命名工具)",
                    "args": {},
                    "status": 1,
                    "output": None,
                    "latency_ms": 0,
                    "error": parse_error,
                }
            elif not name:
                record = {
                    "step_index": len(steps) + 1,
                    "tool": "(未命名工具)",
                    "args": {},
                    "status": 1,
                    "output": None,
                    "latency_ms": 0,
                    "error": "模型返回的 tool_call 缺少工具名",
                }
            elif name not in TOOLS:
                record = {
                    "step_index": len(steps) + 1,
                    "tool": name,
                    "args": args,
                    "status": 1,
                    "output": None,
                    "latency_ms": 0,
                    "error": f"模型选择了未注册工具 {name}",
                }
            else:
                call_key = (name, json.dumps(args, ensure_ascii=False, sort_keys=True))
                if call_key in seen_calls:
                    # 模型重复调用完全相同的工具与参数：直接回填提示，避免空转与步数浪费
                    logger.info("agent 跳过重复工具调用：%s %s", name, args)
                    messages.append(
                        {
                            "role": "tool",
                            "tool_name": name,
                            "content": json.dumps(
                                {"note": "该工具已用完全相同的参数执行过，结果见上文；请不要重复调用。"},
                                ensure_ascii=False,
                            ),
                        }
                    )
                    continue
                seen_calls.add(call_key)
                record = _execute_step(len(steps) + 1, name, args, actor.id)
            steps.append(record)

            # 把真实结果（或错误原因）回填给模型，让它决定下一步或纠正参数
            payload = (
                _tool_context(name, record["output"])
                if record["status"] == 0
                else {"error": record.get("error")}
            )
            messages.append(
                {
                    "role": "tool",
                    "tool_name": name,
                    "content": json.dumps(payload, ensure_ascii=False, default=str)[:MAX_OUTPUT_CHARS],
                }
            )
        if aborted:
            break

    if not model_failed:
        if not answer:
            remaining = budget - (time.perf_counter() - started)
            if remaining > 2:
                summary_started = time.perf_counter()
                response = llm.chat(
                    cfg,
                    messages + [{"role": "system", "content": SUMMARY_PROMPT}],
                    temperature=0,
                    timeout=min(float(cfg.timeout), remaining),
                )
                model_calls += 1
                model_ms += int((time.perf_counter() - summary_started) * 1000)
                if response:
                    answer = (
                        ((response.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
                    ).strip()
        if not answer:
            # 模型未给最终文本：用规则摘要复述真实工具结果（仍标注模型链路）
            answer, citations, status = _compose_answer(query, steps, source_label)
        else:
            citations = _collect_citations(steps)
            status = _status_from_steps(steps)
        # 因步数上限 / 总预算中止时任务并未按计划完成，不能标成功（A-05/A-06）
        limited = stop_reason.startswith("已达到最大步数") or "预算" in stop_reason
        if limited:
            status = 2 if status == 0 else status
            if not error_message:
                error_message = f"{stop_reason}，任务未按计划完成，回答仅基于已完成步骤"
        if status != 0 and not error_message:
            error_message = "部分工具失败或被拒绝（模型已收到错误反馈并据此作答）"

    return {
        "plan_source": source_label,
        "model_failed": model_failed,
        "steps": steps,
        "answer": answer,
        "citations": citations,
        "status": status,
        "error_message": error_message,
        "plan_meta": {
            "model": cfg.model,
            "provider": llm.provider(cfg),
            "label": cfg.label,
            "model_calls": model_calls,
            "model_ms": model_ms,
            "nudges": nudges,
            "auto_retrievals": auto_retrievals,
            "stop_reason": stop_reason,
            "budget_seconds": budget,
            "total_ms": int((time.perf_counter() - started) * 1000),
        },
    }


def _unavailable_reason(cfg: LLMConfig) -> str | None:
    """判断一条链路是否"根本没配置好"，避免把缺 key 当成网络超时去重试。"""
    if not cfg.enabled:
        return f"{cfg.model or '模型'} 未配置（base_url/model 为空）"
    if llm.provider(cfg) == "openai_compatible" and "dashscope" in cfg.base_url and not cfg.key_set:
        return "未配置 API Key（AGENT_LLM_API_KEY / DASHSCOPE_API_KEY）"
    return None


def _run_local_plan(query: str, actor: User, force_local: bool, reason: str | None = None) -> dict:
    plan = _local_plan(query, actor.role)
    executed, stop_reason, timed_out = _run_steps(plan, actor.id)
    answer, citations, status = _compose_answer(query, executed, "local")
    error_message = reason
    if timed_out:
        error_message = f"{error_message}；{stop_reason}" if error_message else stop_reason
    elif any(step["status"] != 0 for step in executed):
        error_message = f"{error_message}；部分工具失败或被拒绝" if error_message else "部分工具失败或被拒绝"
    return {
        "plan_source": "local",
        "model_failed": False,
        "steps": executed,
        "answer": answer,
        "citations": citations,
        "status": status,
        "error_message": error_message,
        "plan_meta": {
            "model": None,
            "provider": None,
            "label": "local",
            "model_calls": 0,
            "model_ms": 0,
            "nudges": 0,
            "stop_reason": "规则规划执行完成（未调用模型）",
            "forced": bool(force_local),
            "total_ms": None,
        },
    }


def run_agent(
    db: Session,
    query: str,
    actor: User,
    max_steps: int = 5,
    force_local: bool = False,
    rag_mode: str | None = None,
    session_no: str | None = None,
) -> dict:
    started_wall = datetime.now()
    run_no = f"AR{started_wall:%Y%m%d%H%M%S}{db.query(AgentRun).count() % 100:02d}"
    # 模型服务管理页配置了默认服务商时优先使用；否则回落环境变量 Agent 链路
    from app.services import platform as platform_service

    primary = platform_service.resolve_llm(db, "agent")
    fallback = settings.agent_fallback_llm
    run = AgentRun(
        run_no=run_no,
        query=query,
        planner="local",
        status=9,
        steps_count=0,
        max_steps=min(max_steps, settings.agent_max_steps),
        started_at=started_wall,
        actor_id=actor.id,
        session_no=(session_no or "").strip()[:40] or None,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    outcome: dict | None = None
    degradation: list[str] = []

    # --- 单链路：RAG 检索与业务工具统一由同一次模型规划循环编排 ---
    # rag_mode='no_rag' 时把知识检索工具从工具集中剔除（仅业务工具/直答）；
    # 其余情况一条链路全量编排：search_knowledge_rag（含评估-改写-重排迭代）+ 业务工具。
    exclude_tools = {"search_knowledge", "search_knowledge_rag"} if rag_mode == "no_rag" else None

    if outcome is None:
        if not force_local:
            reason = _unavailable_reason(primary)
            if reason:
                degradation.append(f"主模型 {primary.model} 不可用：{reason}")
            else:
                first = _run_llm_loop(
                    query, actor, run.max_steps, primary, f"llm:{primary.model}", exclude_tools=exclude_tools
                )
                if not first["model_failed"]:
                    outcome = first
                else:
                    degradation.append(first["error_message"] or f"主模型 {primary.model} 调用失败")
            if outcome is None:
                reason = _unavailable_reason(fallback)
                if reason:
                    degradation.append(f"兜底模型不可用：{reason}")
                else:
                    second = _run_llm_loop(
                        query, actor, run.max_steps, fallback, f"llm:{fallback.model}", exclude_tools=exclude_tools
                    )
                    if not second["model_failed"]:
                        second["plan_meta"]["primary_error"] = "；".join(degradation) or None
                        second["plan_meta"]["fallback_used"] = True
                        second["error_message"] = "；".join(degradation) + f"，已降级为 {fallback.model}"
                        outcome = second
                    else:
                        degradation.append(second["error_message"] or f"兜底模型 {fallback.model} 调用失败")
            if outcome is None:
                headline = "Agent 模型未配置，已降级为本地/规则规划"
                detail = "；".join(item for item in degradation if item)
                outcome = _run_local_plan(
                    query, actor, force_local, f"{headline}（{detail}）" if detail else headline
                )
                outcome["plan_meta"]["degradation"] = degradation
        else:
            outcome = _run_local_plan(query, actor, True)

    # 持久化执行记录（plan_source 写入 planner 字段，页面与接口统一读取）
    for step in outcome["steps"]:
        db.add(
            AgentStep(
                run_id=run.id,
                step_index=step["step_index"],
                tool_name=step["tool"],
                tool_input=step.get("args") or {},
                tool_output=step.get("output"),
                status=step["status"],
                error_message=step.get("error"),
                latency_ms=step.get("latency_ms"),
            )
        )
    finished = datetime.now()
    run.steps_count = len(outcome["steps"])
    run.status = outcome["status"]
    run.answer = outcome["answer"]
    run.citations = outcome["citations"]
    run.finished_at = finished
    run.duration_ms = max(0, int((finished - started_wall).total_seconds() * 1000))
    run.error_message = (outcome["error_message"] or "")[:255] or None
    run.planner = outcome["plan_source"]
    run.stop_reason = (str((outcome.get("plan_meta") or {}).get("stop_reason") or "")[:120]) or None
    db.commit()

    return {
        "run_no": run.run_no,
        "query": query,
        "session_no": run.session_no,
        "planner": run.planner,
        "plan_source": run.planner,
        "plan_meta": outcome["plan_meta"],
        "llm_enabled": llm.available(primary),
        "llm_provider": outcome["plan_meta"].get("provider"),
        "llm_model": outcome["plan_meta"].get("model"),
        "status": run.status,
        "answer": run.answer,
        "citations": run.citations,
        "steps": [
            {
                "step_index": step.step_index,
                "tool_name": step.tool_name,
                "tool_input": step.tool_input,
                "tool_output": step.tool_output,
                "status": step.status,
                "error_message": step.error_message,
                "latency_ms": step.latency_ms,
            }
            for step in db.scalars(select(AgentStep).where(AgentStep.run_id == run.id).order_by(AgentStep.step_index))
        ],
        "steps_count": run.steps_count,
        "max_steps": run.max_steps,
        "duration_ms": run.duration_ms,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "error_message": run.error_message,
        "stop_reason": run.stop_reason,
    }