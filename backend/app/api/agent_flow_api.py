"""智能体可视化编排：方案持久化、结构校验与可执行 DAG。

设计口径（对齐可视化画布，适配甘谷云路现有能力）：
- 画布节点/连线是真实执行计划：start → … → end 按拓扑序执行；
- 节点类型 start / rag / tool / condition / llm / end；
- condition 按 sourceHandle=true|false 选择唯一分支；
- 逐步记录执行状态、耗时与摘要，失败如实标记，不伪造成功；
- RAG 复用 knowledge.search + build_context，模型走 platform.resolve_llm + llm.chat，
  工具复用 agent.execute_tool，均不重复造轮子。
"""
from __future__ import annotations

import asyncio
import json
import re
import time
from collections import Counter, defaultdict, deque
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_roles
from app.models.entities import AgentFlow, User
from app.services import agent as agent_service
from app.services import knowledge, llm, platform

router = APIRouter(tags=["智能体可视化编排"])

VALID_TYPES = {"start", "rag", "tool", "condition", "llm", "end"}
TYPE_LABELS = {
    "start": "接收问题", "rag": "知识检索", "tool": "工具调用",
    "condition": "条件分支", "llm": "大模型回答", "end": "输出答案",
}
# 画布工具下拉项：与 agent 页可用工具对齐（甘谷云路真实工具）
FLOW_TOOLS = [
    {"value": "search_knowledge", "label": "知识检索（简单）"},
    {"value": "query_route_health", "label": "路线健康 / PCI"},
    {"value": "query_inspections", "label": "巡查记录查询"},
    {"value": "calculate_metrics", "label": "指标统计"},
    {"value": "get_element_detail", "label": "路面要素详情"},
    {"value": "query_weather", "label": "实时天气"},
    {"value": "query_weather_alert", "label": "气象灾害预警"},
    {"value": "query_rain_nowcast", "label": "分钟级降水预报"},
    {"value": "web_search", "label": "联网搜索"},
]


def _default_graph() -> dict:
    return {
        "name": "默认编排",
        "nodes": [
            {"id": "n-start", "type": "start", "x": 40, "y": 180, "config": {"label": "接收问题"}},
            {"id": "n-rag", "type": "rag", "x": 260, "y": 180, "config": {"label": "知识检索", "top_k": 3}},
            {"id": "n-llm", "type": "llm", "x": 480, "y": 180,
             "config": {"label": "大模型回答", "system_prompt": "", "temperature": 0.3}},
            {"id": "n-end", "type": "end", "x": 700, "y": 180, "config": {"label": "输出答案"}},
        ],
        "edges": [
            {"id": "e1", "source": "n-start", "target": "n-rag", "sourceHandle": ""},
            {"id": "e2", "source": "n-rag", "target": "n-llm", "sourceHandle": ""},
            {"id": "e3", "source": "n-llm", "target": "n-end", "sourceHandle": ""},
        ],
    }


class FlowNodeIn(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    type: str = Field(..., description="start/rag/tool/condition/llm/end")
    x: float = Field(default=0, description="画布横坐标")
    y: float = Field(default=0, description="画布纵坐标")
    config: dict = Field(default_factory=dict)


class FlowEdgeIn(BaseModel):
    id: str = Field(default="", max_length=64)
    source: str = Field(..., min_length=1, max_length=64)
    target: str = Field(..., min_length=1, max_length=64)
    sourceHandle: str = Field(default="", max_length=20)


class FlowGraphIn(BaseModel):
    id: int | None = Field(default=None, description="方案 id；不传则新建方案")
    name: str = Field(default="默认编排", max_length=80)
    nodes: list[FlowNodeIn] = Field(default_factory=list, max_length=60)
    edges: list[FlowEdgeIn] = Field(default_factory=list, max_length=120)
    activate: bool = Field(default=False, description="保存后是否设为当前启用方案")


class FlowRunIn(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)
    flow_id: int | None = Field(default=None, description="指定方案 id；不传则用当前启用方案")


class FlowActivateIn(BaseModel):
    id: int = Field(..., description="要启用的方案 id")


def _active_row(db: Session) -> AgentFlow | None:
    row = db.scalar(select(AgentFlow).where(AgentFlow.is_active == 1))
    if row:
        return row
    row = db.scalar(select(AgentFlow).order_by(AgentFlow.id).limit(1))
    if row:
        row.is_active = 1
        db.commit()
    return row


def _row_summary(row: AgentFlow) -> dict:
    try:
        node_count = len(json.loads(row.nodes_json or "[]"))
        edge_count = len(json.loads(row.edges_json or "[]"))
    except Exception:  # noqa: BLE001
        node_count = edge_count = 0
    return {
        "id": row.id, "name": row.name, "is_active": bool(row.is_active),
        "node_count": node_count, "edge_count": edge_count,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
    }


def _to_dict(graph: FlowGraphIn) -> dict:
    return {
        "name": graph.name,
        "nodes": [n.model_dump() for n in graph.nodes],
        "edges": [e.model_dump() for e in graph.edges],
    }


def _from_row(row: AgentFlow | None) -> dict:
    if not row:
        return _default_graph()
    try:
        nodes = json.loads(row.nodes_json or "[]")
        edges = json.loads(row.edges_json or "[]")
        if not isinstance(nodes, list) or not isinstance(edges, list):
            raise ValueError("bad graph")
        return {"name": row.name or "默认编排", "nodes": nodes, "edges": edges}
    except Exception:  # noqa: BLE001 - 数据损坏回退默认图，不阻塞页面
        return _default_graph()


def validate_graph(graph: dict) -> list[str]:
    """返回结构错误列表；空列表表示可执行。"""
    nodes = graph.get("nodes") or []
    edges = graph.get("edges") or []
    errors: list[str] = []
    if not nodes:
        return ["画布为空：请拖入「开始」与「结束」节点"]

    ids = [str(n.get("id") or "") for n in nodes]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        errors.append(f"节点 ID 重复：{', '.join(sorted(dup))}")
    bad_types = sorted({str(n.get("type")) for n in nodes} - VALID_TYPES)
    if bad_types:
        errors.append(f"未知节点类型：{', '.join(bad_types)}")

    counts = Counter(str(n.get("type")) for n in nodes)
    if counts.get("start", 0) != 1:
        errors.append(f"需要且仅能有一个「开始」节点（当前 {counts.get('start', 0)} 个）")
    if counts.get("end", 0) < 1:
        errors.append("至少需要一个「结束」节点")

    id_set = set(ids)
    for i, e in enumerate(edges, 1):
        if e.get("source") not in id_set or e.get("target") not in id_set:
            errors.append(f"第 {i} 条连线指向不存在的节点")

    outs: dict[str, list[dict]] = defaultdict(list)
    ins: dict[str, list[dict]] = defaultdict(list)
    for e in edges:
        outs[e.get("source")].append(e)
        ins[e.get("target")].append(e)

    for n in nodes:
        nid, ntype = n.get("id"), n.get("type")
        label = (n.get("config") or {}).get("label") or TYPE_LABELS.get(ntype, ntype)
        if ntype == "end" and outs.get(nid):
            errors.append(f"「{label}」是终点，不能有出边")
        if ntype != "end" and not outs.get(nid):
            errors.append(f"「{label}」没有连出下一步")
        if ntype == "start" and ins.get(nid):
            errors.append(f"「{label}」是起点，不能有入边")
        if ntype == "condition":
            handles = {e.get("sourceHandle") or "" for e in outs.get(nid, [])}
            if not {"true", "false"}.issubset(handles):
                errors.append(f"「{label}」需要同时连出 true 与 false 两条分支")

    # Kahn 判环
    indeg = {i: len(ins.get(i, [])) for i in id_set}
    queue = deque(i for i, d in indeg.items() if d == 0)
    seen = 0
    while queue:
        cur = queue.popleft()
        seen += 1
        for e in outs.get(cur, []):
            t = e.get("target")
            if t in indeg:
                indeg[t] -= 1
                if indeg[t] == 0:
                    queue.append(t)
    if seen != len(id_set):
        errors.append("编排图存在环，无法按拓扑序执行")

    starts = [n for n in nodes if n.get("type") == "start"]
    if len(starts) == 1 and not errors:
        reachable = {starts[0]["id"]}
        stack = [starts[0]["id"]]
        while stack:
            cur = stack.pop()
            for e in outs.get(cur, []):
                if e.get("target") not in reachable:
                    reachable.add(e["target"])
                    stack.append(e["target"])
        if reachable != id_set:
            errors.append("存在从「开始」不可达的孤立节点")
    return errors


def _topo_order(nodes: list[dict], edges: list[dict]) -> list[dict]:
    indeg = {n["id"]: 0 for n in nodes}
    for e in edges:
        if e["target"] in indeg:
            indeg[e["target"]] += 1
    queue = deque(n["id"] for n in nodes if indeg[n["id"]] == 0)
    by_id = {n["id"]: n for n in nodes}
    order: list[dict] = []
    while queue:
        nid = queue.popleft()
        order.append(by_id[nid])
        for e in edges:
            if e["source"] == nid and e["target"] in indeg:
                indeg[e["target"]] -= 1
                if indeg[e["target"]] == 0:
                    queue.append(e["target"])
    return order


def eval_condition(expr: str, question: str) -> bool:
    expr = (expr or "always").strip()
    low = expr.lower()
    if low in ("always", "true", "是", "默认"):
        return True
    if low in ("never", "false", "否"):
        return False
    if low.startswith("contains:"):
        keys = [k.strip() for k in expr.split(":", 1)[1].split(",") if k.strip()]
        return any(k in question for k in keys)
    m = re.match(r"^length\s*(>=|<=|>|<|=)\s*(\d+)$", low)
    if m:
        op, num = m.group(1), int(m.group(2))
        size = len(question)
        return {
            ">": size > num, "<": size < num, "=": size == num,
            ">=": size >= num, "<=": size <= num,
        }[op]
    return False


def _active_subgraph(graph: dict, question: str) -> tuple[list[dict], list[dict], list[tuple[str, str]]]:
    nodes, edges = graph["nodes"], graph["edges"]
    by_id = {n["id"]: n for n in nodes}
    outs: dict[str, list[dict]] = defaultdict(list)
    for e in edges:
        outs[e["source"]].append(e)

    start = next(n for n in nodes if n["type"] == "start")
    active: set[str] = set()
    decisions: list[tuple[str, str]] = []
    queue = [start["id"]]
    while queue:
        nid = queue.pop(0)
        if nid in active:
            continue
        active.add(nid)
        node = by_id[nid]
        candidates = outs.get(nid, [])
        if node["type"] == "condition":
            expr = str((node.get("config") or {}).get("expression") or "always")
            branch = "true" if eval_condition(expr, question) else "false"
            decisions.append((nid, f"{expr} → {branch}"))
            candidates = [e for e in candidates if (e.get("sourceHandle") or "") == branch] \
                or [e for e in candidates if not e.get("sourceHandle")]
        for e in candidates:
            if e["target"] not in active:
                queue.append(e["target"])

    active_edges = [e for e in edges if e["source"] in active and e["target"] in active]
    return _topo_order([n for n in nodes if n["id"] in active], active_edges), active_edges, decisions


def _tool_args(tool: str, config: dict, question: str) -> dict:
    raw = config.get("args") or {}
    if isinstance(raw, str):
        try:
            raw = json.loads(raw) if raw.strip() else {}
        except Exception:  # noqa: BLE001
            raw = {}
    if isinstance(raw, dict) and raw:
        return dict(raw)
    if tool == "search_knowledge":
        return {"query": question, "top_k": int(config.get("top_k") or 3)}
    if tool == "query_route_health":
        return {}
    if tool == "query_weather":
        return {"city": config.get("city") or "太原"}
    return {}


@router.get("/flow/tools")
def flow_tools(_=Depends(get_current_user)):
    """画布工具节点的可选工具清单。"""
    return {"code": 0, "message": "ok", "data": {"tools": FLOW_TOOLS}}


@router.get("/flow")
def get_flow(flow_id: int | None = None, db: Session = Depends(get_db), _=Depends(get_current_user)):
    row = db.scalar(select(AgentFlow).where(AgentFlow.id == flow_id)) if flow_id else _active_row(db)
    if not row:
        graph = _default_graph()
        row = AgentFlow(
            name=graph["name"], is_active=1,
            nodes_json=json.dumps(graph["nodes"], ensure_ascii=False),
            edges_json=json.dumps(graph["edges"], ensure_ascii=False),
        )
        db.add(row)
        db.commit()
        db.refresh(row)
    graph = _from_row(row)
    return {
        "code": 0, "message": "ok",
        "data": {**graph, "id": row.id, "is_active": bool(row.is_active),
                 "updated_at": row.updated_at.isoformat() if row.updated_at else None},
    }


@router.get("/flow/list")
def list_flows(db: Session = Depends(get_db), _=Depends(get_current_user)):
    rows = db.scalars(select(AgentFlow).order_by(AgentFlow.id)).all()
    return {"code": 0, "message": "ok", "data": {"list": [_row_summary(r) for r in rows]}}


@router.put("/flow")
def save_flow(body: FlowGraphIn, db: Session = Depends(get_db), _=Depends(require_roles("admin"))):
    graph = _to_dict(body)
    errors = validate_graph(graph)
    if errors:
        raise HTTPException(status_code=400, detail="；".join(errors))
    row = db.scalar(select(AgentFlow).where(AgentFlow.id == body.id)) if body.id else None
    is_new = row is None
    if is_new:
        row = AgentFlow()
        db.add(row)
    row.name = body.name.strip() or "默认编排"
    row.nodes_json = json.dumps(graph["nodes"], ensure_ascii=False)
    row.edges_json = json.dumps(graph["edges"], ensure_ascii=False)
    if body.activate or is_new:
        for other in db.scalars(select(AgentFlow)).all():
            other.is_active = 0
        row.is_active = 1
    db.commit()
    db.refresh(row)
    return {
        "code": 0,
        "message": ("新建并启用方案「%s」" if is_new else "方案「%s」已保存") % row.name,
        "data": {"id": row.id, "is_active": bool(row.is_active),
                 "node_count": len(graph["nodes"]), "edge_count": len(graph["edges"])},
    }


@router.post("/flow/activate")
def activate_flow(body: FlowActivateIn, db: Session = Depends(get_db), _=Depends(require_roles("admin"))):
    row = db.scalar(select(AgentFlow).where(AgentFlow.id == body.id))
    if not row:
        raise HTTPException(status_code=404, detail="方案不存在")
    for other in db.scalars(select(AgentFlow)).all():
        other.is_active = 0
    row.is_active = 1
    db.commit()
    return {"code": 0, "message": "已启用方案「%s」" % row.name, "data": {"id": row.id}}


@router.delete("/flow/{flow_id}")
def delete_flow(flow_id: int, db: Session = Depends(get_db), _=Depends(require_roles("admin"))):
    row = db.scalar(select(AgentFlow).where(AgentFlow.id == flow_id))
    if not row:
        raise HTTPException(status_code=404, detail="方案不存在")
    total = len(db.scalars(select(AgentFlow.id)).all())
    if total <= 1:
        raise HTTPException(status_code=400, detail="至少需要保留一个编排方案")
    was_active = bool(row.is_active)
    db.delete(row)
    db.flush()
    if was_active and not _active_row(db):
        remaining = db.scalar(select(AgentFlow).order_by(AgentFlow.id).limit(1))
        if remaining:
            remaining.is_active = 1
    db.commit()
    return {"code": 0, "message": "方案已删除", "data": {"id": flow_id}}


@router.post("/flow/validate")
def check_flow(body: FlowGraphIn, _=Depends(get_current_user)):
    errors = validate_graph(_to_dict(body))
    return {"code": 0 if not errors else 1, "message": "校验通过" if not errors else "；".join(errors),
            "data": {"errors": errors}}


@router.post("/flow/run")
async def run_flow(body: FlowRunIn, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    row = db.scalar(select(AgentFlow).where(AgentFlow.id == body.flow_id)) if body.flow_id else _active_row(db)
    graph = _from_row(row)
    errors = validate_graph(graph)
    if errors:
        return {"code": 1, "message": "编排图结构不合法：" + "；".join(errors), "data": {"errors": errors}}

    question = body.question.strip()
    order, active_edges, decisions = _active_subgraph(graph, question)
    cfg = platform.get_orchestration(db)
    base_prompt = (cfg.system_prompt if cfg and cfg.system_prompt else platform.DEFAULT_SYSTEM_PROMPT)
    base_top_k = int(cfg.top_k) if cfg else 3
    base_temp = float(cfg.temperature) if cfg else 0.3
    llm_cfg = platform.resolve_llm(db, "agent")
    model_ready = llm.available(llm_cfg)

    steps: list[dict[str, Any]] = []
    state: dict[str, Any] = {"question": question, "context": "", "citations": [], "answer": ""}
    decision_map = dict(decisions)

    for node in order:
        t0 = time.perf_counter()
        nid, ntype = node["id"], node["type"]
        node_cfg = node.get("config") or {}
        label = node_cfg.get("label") or TYPE_LABELS.get(ntype, ntype)
        step: dict[str, Any] = {"node_id": nid, "type": ntype, "label": label, "status": "ok", "detail": ""}
        try:
            if ntype == "start":
                step["detail"] = f"接收问题（{len(question)} 字）"
            elif ntype == "rag":
                hits = knowledge.search(db, question, top_k=int(node_cfg.get("top_k") or base_top_k))
                if hits:
                    state["context"] += ("\n\n" if state["context"] else "") + knowledge.build_context(hits)
                step["detail"] = f"召回 {len(hits)} 条相关条文" if hits else "知识库未命中相关条文"
            elif ntype == "tool":
                tool = node_cfg.get("tool") or "search_knowledge"
                output = agent_service.execute_tool(tool, _tool_args(tool, node_cfg, question), user.id)
                state["context"] += ("\n\n" if state["context"] else "") + f"【工具 {tool}】\n{json.dumps(output, ensure_ascii=False, default=str)[:2000]}"
                step["detail"] = f"{tool}：调用成功"
            elif ntype == "condition":
                branch = "true" if decision_map.get(nid, "").endswith("true") else "false"
                step["detail"] = decision_map.get(nid, "条件判定") + f"，执行 {branch} 分支"
            elif ntype == "llm":
                system = (node_cfg.get("system_prompt") or "").strip() or base_prompt
                if not system:
                    system = "你是甘谷云路智慧运维助手，依据给定材料严谨作答并标注出处，不得编造条号。"
                if state["context"]:
                    system += (
                        "\n\n## 编排链路提供的依据（RAG / 工具结果）\n"
                        "请优先依据下列材料作答并标注出处；材料不足时如实说明，不得编造条号。\n\n"
                        + state["context"]
                    )
                if not model_ready:
                    step["status"] = "error"
                    step["detail"] = "未配置可用模型：请在「模型服务管理」添加默认服务商"
                else:
                    temp = node_cfg.get("temperature")
                    temperature = float(temp) if temp is not None else base_temp
                    # 必须显式传 timeout：llm.chat 默认走 cfg.timeout（这里约 30s），
                    # qwen3.8-max 带 RAG 上下文生成常超 30s，不传会被内部超时砍成 None，
                    # 表现为「模型未返回有效结果」而非真实错误。这里与外层 wait_for 保持一致。
                    resp = await asyncio.wait_for(
                        asyncio.to_thread(
                            llm.chat, llm_cfg,
                            [{"role": "system", "content": system}, {"role": "user", "content": question}],
                            None, temperature, 120.0,
                        ),
                        timeout=130,
                    )
                    if not resp:
                        step["status"] = "error"
                        step["detail"] = "模型未返回有效结果"
                    else:
                        choices = resp.get("choices") or []
                        content = ""
                        if choices:
                            msg = choices[0].get("message") or {}
                            content = str(msg.get("content") or "")
                        state["answer"] = content.strip()
                        step["detail"] = f"生成回答 {len(state['answer'])} 字"
            elif ntype == "end":
                step["detail"] = "输出最终答案"
            else:
                step["status"] = "error"
                step["detail"] = f"不支持的节点类型：{ntype}"
        except asyncio.TimeoutError:
            step["status"] = "error"
            step["detail"] = "节点执行超时（120s）"
        except Exception as exc:  # noqa: BLE001 - 单节点失败不中断链路，但如实标记
            step["status"] = "error"
            step["detail"] = f"{type(exc).__name__}: {exc}"[:300]
        step["elapsed_ms"] = int((time.perf_counter() - t0) * 1000)
        steps.append(step)

    answer = state["answer"] or "（本次编排链路未生成答案，请检查大模型节点及其上游配置）"
    return {
        "code": 0,
        "message": "编排执行完成",
        "data": {
            "answer": answer,
            "citations": state["citations"],
            "steps": steps,
            "active_path": [s["node_id"] for s in steps],
            "elapsed_ms": sum(s.get("elapsed_ms", 0) for s in steps),
        },
    }
