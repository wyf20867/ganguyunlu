"""多智能体协同研判编排（公路养护运维语境，扩展能力，独立于单 Agent 链路）。

真实的多 Agent 要素，逐条可查：
1. 多个角色各自独立的 system prompt 与 messages 链（不是同一条链换工具）；
2. 协调 Agent 由模型产出派发计划，决定启用哪些角色、各自任务、依赖关系；
3. 专业子 Agent 分两波并行执行，每个只能用自己域内的工具；工具仍走
   app.services.agent.execute_tool，因此角色/权限校验完全复用，不绕过；
4. 共享事实板 blackboard：后一批 Agent 读前一批 Agent 的真实产出作为输入，
   「规程检索员」的检索依据来自「路况数据员」查到的真实病害/PCI；
5. 审核 Agent 汇总并裁决：检查失败项、冲突与引用，生成最终答复；
6. 父子运行记录：协调步骤为父，各子 Agent / 审核步骤挂到父步骤下。

与智矿云源项目的差异（本目标项目约定）：
- LLM 走 `app.services.llm.chat`（非流式、同步 httpx，返回 dict|None），因此所有
  模型调用与工具调用都通过 `asyncio.to_thread` 放到线程池，避免阻塞事件循环，
  保证 SSE 事件可以被实时消费；不逐 token 流式，但每个阶段/角色完成都会推事件；
- 工具层从 `call_tool` 换成 `execute_tool(name, args, actor_id)`（返回 dict，异常
  抛 BizError），工具 schema 复用 agent.py 的角色感知生成器 `_tool_specs_for_llm`；
- 计划 JSON 解析失败 / 模型不可用时降级为内置规则并标注 plan_source=rule，
  绝不把规则结果说成模型决策，也不伪造任何工具结果。
"""
from __future__ import annotations

import asyncio
import json
import re
import time

from app.services.agent import TOOLS, _tool_specs_for_llm, execute_tool
from app.services.llm import chat

# 整条协同链路的总墙钟上限（秒），覆盖协调 + 两批子 Agent + 审核。
# 本项目 LLM 为非流式，单次调用受 cfg.timeout 约束，这里留足整条链路的余量。
MULTI_AGENT_TIMEOUT = 240
# 每个子 Agent 最多调用几次工具，避免单个角色拖垮整条链路
MAX_TOOLS_PER_AGENT = 2
# 事实板里每个角色的结论长度（写进库与推给前端的摘要）
MAX_SUMMARY_CHARS = 600
# 本项目服务区，外部气象工具默认查询地点
DEFAULT_CITY = "甘谷县"

COORDINATOR_PROMPT = """你是「甘谷云路」道路智慧运维平台的多智能体协同研判协调员。把用户的问题拆成子任务，派给下面的专业智能体。

可用角色（role 必须原样使用）：
- data_agent 路况数据员：查路况健康/PCI、病害分布、薄弱路段单元、巡查记录、闭环指标
- weather_agent 外部气象员：查逐日天气、官方生效气象灾害预警、未来 2 小时分钟级降水，判断养护施工窗口与防汛风险
- policy_agent 规程检索员：检索本地养护规范知识库里的处置条款、技术标准与阈值，必要时联网查最新规范

规则：
- 只输出一个 JSON 对象，不要任何解释或 Markdown 围栏。
- 格式：{"scenario":"一句话场景", "assignments":[{"role":"data_agent","task":"一句中文子任务","depends_on":[]}, ...]}
- 至少派发 2 个不同角色，每个角色最多出现一次。
- 若问题涉及「按规范/规程处置」，让 policy_agent 的 depends_on 填 ["data_agent"]，
  这样它能拿到路况数据员查到的真实病害类型/PCI 再决定检索词；其他角色依赖留空数组。
- 派给 weather_agent 的任务必须带一个查询城市；用户没说地点就写「甘谷县」，
  避免外部气象工具因缺少城市/经纬度而只能请求补充信息。
- task 只描述要查什么，不要替子智能体编造结论、条号或数据。
"""

REVIEWER_PROMPT = """你是「甘谷云路」多智能体协同研判的审核汇总员，负责把各智能体写进共享事实板的结论合成一份最终答复。

硬性要求：
- 只能使用事实板里真实出现的数据与条文，严禁编造条号、数值或结论。
- 任一智能体标记「失败 / 未取到」时，必须在答复中明确写出哪部分信息不足，
  不得把失败说成「无病害」「无预警」「不会下雨」或「可以施工」。
- 若不同智能体的结论互相冲突，指出冲突并给出保守建议，不要擅自抹平。
- 结构：① 结论（先给一句可执行判断）② 依据（分条列出，注明来自哪个智能体）
  ③ 建议动作（养护 / 巡查 / 工单 / 施工窗口安排）④ 信息不足与风险提示。
- 引用只允许写事实板中真实检索到的「《规范名》第X条」，没有就写「本次未检索到规范条文」。
- 中文、专业、简洁，总长控制在 500 字内。
"""

# 5 个角色中的 3 个专业子 Agent（另两个是协调 / 审核，不调用工具）。
# 工具集按职责隔离，且会再与当前账号角色权限求交集（见 role_schemas）。
WORKER_ROLES = {
    "data_agent": {
        "name": "路况数据员",
        "tools": ["query_route_health", "query_inspections", "get_element_detail", "calculate_metrics"],
        "duty": "查询路况健康与 PCI 分布、薄弱路段单元、巡查上报记录、工单闭环指标等平台业务数据",
        "default_task": "查询当前路况健康（PCI）、主要病害类型与薄弱路段单元，给出数据要点",
    },
    "weather_agent": {
        "name": "外部气象员",
        "tools": ["query_weather", "query_weather_alert", "query_rain_nowcast"],
        "duty": "查询外部逐日天气、官方生效气象灾害预警与未来 2 小时分钟级降水，判断养护施工窗口与防汛风险",
        "default_task": "查询未来逐日天气、当前生效气象预警与未来 2 小时降水趋势，判断室外养护作业风险",
    },
    "policy_agent": {
        "name": "规程检索员",
        "tools": ["search_knowledge", "search_knowledge_rag", "web_search"],
        "duty": "检索本地养护规范知识库，找出与当前病害/作业风险对应的处置条款、技术标准与阈值，必要时联网查新",
        "default_task": "检索与当前病害类型对应的养护处置规范、技术指标与施工条件要求",
    },
}

# 派发计划的稳定排序：无依赖的两个角色在第一波，规程检索员带依赖在第二波
ROLE_ORDER = ["data_agent", "weather_agent", "policy_agent"]


def role_schemas(role: str, user_role: str) -> list[dict]:
    """该角色专属的工具 schema 子集：专业分工与账号权限双重隔离。

    复用 agent.py 的 `_tool_specs_for_llm(user_role)`，它会按当前账号角色裁掉无权工具，
    这里再用 WORKER_ROLES[role]["tools"] 取交集，保证模型只会看到本职责域内、且当前
    账号确实有权调用的工具，避免白跑一步拿到 403，也不会越权。
    """
    allowed = {name for name in WORKER_ROLES[role]["tools"] if name in TOOLS}
    specs = _tool_specs_for_llm(user_role)
    return [s for s in specs if s["function"]["name"] in allowed]


def default_plan() -> dict:
    """模型计划解析失败 / 不可用时的内置分解规则；调用方必须标注 plan_source=rule。"""
    return {
        "scenario": "路况病害与养护施工条件综合研判",
        "assignments": [
            {"role": "data_agent", "task": WORKER_ROLES["data_agent"]["default_task"], "depends_on": []},
            {"role": "weather_agent", "task": WORKER_ROLES["weather_agent"]["default_task"], "depends_on": []},
            {
                "role": "policy_agent",
                "task": WORKER_ROLES["policy_agent"]["default_task"],
                "depends_on": ["data_agent"],
            },
        ],
    }


def parse_plan(raw: str) -> dict:
    """解析协调 Agent 的 JSON 计划；任何不合规都抛 ValueError 交由上层降级。"""
    if not raw or not raw.strip():
        raise ValueError("协调 Agent 返回为空")
    cleaned = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("协调 Agent 未输出 JSON 对象")
    data = json.loads(cleaned[start : end + 1])
    assigns = data.get("assignments")
    if not isinstance(assigns, list) or not assigns:
        raise ValueError("派发计划缺少 assignments")

    seen: set[str] = set()
    out: list[dict] = []
    for item in assigns:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        if role not in WORKER_ROLES or role in seen:
            continue
        seen.add(role)
        deps = item.get("depends_on") or []
        if not isinstance(deps, list):
            deps = []
        # 只保留对 data_agent 的有效依赖，避免自依赖/环/不存在的角色
        deps = [d for d in deps if d == "data_agent" and role != "data_agent"]
        task = str(item.get("task") or "").strip()[:300] or WORKER_ROLES[role]["default_task"]
        out.append({"role": role, "task": task, "depends_on": deps})
    if len(out) < 2:
        raise ValueError("有效派发角色少于 2 个")
    out.sort(key=lambda a: ROLE_ORDER.index(a["role"]))
    return {
        "scenario": str(data.get("scenario") or "综合研判")[:200],
        "assignments": out,
    }


def redact_args(args: dict) -> dict:
    """推给前端 / 写进轨迹前对疑似敏感参数做轻量脱敏（工具参数本身不含密钥）。"""
    out: dict = {}
    for key, value in (args or {}).items():
        if any(word in str(key).lower() for word in ("key", "token", "password", "secret")):
            out[key] = "***"
        else:
            out[key] = value
    return out


def tool_state(result) -> tuple[bool, str]:
    """把 execute_tool 的返回值判成 (是否取到事实, 错误摘要)。

    execute_tool 正常返回 dict；部分外部工具把「无 Token / 服务不可达」包在
    {"error": ...} 里一并返回，这里如实识别为失败，不把失败说成「没有数据」。
    """
    if not isinstance(result, dict):
        return True, ""
    err = result.get("error")
    if err:
        return False, str(err)[:200]
    return True, ""


def extract_citations(name: str, result) -> list[dict]:
    """从知识检索类工具结果里提取真实条文引用（前端按 spec/article_no 展示）。"""
    if name not in ("search_knowledge", "search_knowledge_rag") or not isinstance(result, dict):
        return []
    cites: list[dict] = []
    seen: set[str] = set()
    for hit in (result.get("hits") or [])[:8]:
        spec = hit.get("source_name") or hit.get("doc_code") or "资料"
        article_no = hit.get("clause_no") or ""
        chunk_index = hit.get("chunk_no") or ""
        key = f"{spec}|{article_no}|{chunk_index}"
        if key in seen:
            continue
        seen.add(key)
        cites.append(
            {
                "spec": spec,
                "article_no": article_no,
                "chunk_index": chunk_index,
                "score": hit.get("score"),
                "quote": (hit.get("content") or "")[:120],
            }
        )
    return cites


def _assistant_tool_msg(msg: dict) -> dict:
    """把模型返回的 assistant(tool_calls) 还原成可回填的 messages 项。"""
    calls = []
    for i, tc in enumerate(msg.get("tool_calls") or []):
        fn = tc.get("function") or {}
        args = fn.get("arguments") or "{}"
        if isinstance(args, dict):
            args = json.dumps(args, ensure_ascii=False)
        calls.append(
            {
                "id": tc.get("id") or f"call_{i}",
                "type": "function",
                "function": {"name": fn.get("name"), "arguments": args},
            }
        )
    return {"role": "assistant", "content": msg.get("content") or "", "tool_calls": calls}


def _chunks(text: str, size: int = 60):
    """把一整段文本切成小片，模拟逐字下发（本项目 LLM 非流式，仅用于前端渐进显示）。"""
    for i in range(0, len(text), size):
        yield text[i : i + size]


class Collaboration:
    """一次多智能体协同：协调 → 两波并行专业 Agent → 审核汇总。"""

    def __init__(self, question: str, cfg, user, emit):
        self.question = question
        self.cfg = cfg                       # LLMConfig：由 resolve_llm(db, "agent") 得到
        self.actor_id = getattr(user, "id", None)     # execute_tool 用 id 自行加载用户校验权限
        self.user_role = getattr(user, "role", "") or ""
        self.emit = emit
        self.started = time.perf_counter()
        self.deadline = self.started + MULTI_AGENT_TIMEOUT
        self.blackboard: dict[str, dict] = {}
        self.steps: list[dict] = []
        self.plan: dict = {}
        self.plan_source = "model"
        self.final_answer = ""
        self.status = "success"
        self.termination_reason = "review_done"
        self.error = ""
        self.tool_calls = 0
        self.all_citations: list[dict] = []

    def elapsed_ms(self) -> int:
        return int((time.perf_counter() - self.started) * 1000)

    def remaining(self) -> float:
        return self.deadline - time.perf_counter()

    async def ask_llm(self, messages: list[dict], tools=None, temperature: float = 0.1, timeout=None):
        """模型调用：chat 是同步阻塞的 httpx 调用，放到线程里避免卡住 SSE 事件循环。

        返回 OpenAI 风格 dict（choices[0].message）或 None（未配置/超时/不可达），
        由调用方决定降级，绝不伪造模型结果。
        """
        left = self.remaining()
        if left <= 0:
            raise asyncio.TimeoutError("已达到多智能体协同总执行时间上限")
        per_call = min(float(timeout if timeout is not None else self.cfg.timeout), left)
        return await asyncio.to_thread(chat, self.cfg, messages, tools, temperature, per_call)

    @staticmethod
    def _message(resp) -> dict | None:
        """从 chat 返回的 dict 里取出 message，异常结构一律返回 None。"""
        if not isinstance(resp, dict):
            return None
        choices = resp.get("choices") or []
        if not choices:
            return None
        return choices[0].get("message") or None

    async def tool(self, name: str, args: dict):
        """工具在独立线程执行：execute_tool 内部自建 Session 并按 actor_id 校验角色权限。

        异常统一转成 {"error": ...} 回填给模型，单个工具失败不中断整条链路。
        """
        def _do():
            try:
                return execute_tool(name, dict(args), self.actor_id)
            except Exception as exc:  # noqa: BLE001 - 工具失败要如实回填，不抛出到整体
                return {"error": f"{type(exc).__name__}: {exc}"}

        return await asyncio.to_thread(_do)

    async def _coordinator(self) -> None:
        self.emit({"type": "stage", "phase": "plan", "label": "协调 Agent 正在拆解任务并派发"})
        # 非流式：在等待模型期间先推一条推理状态，保证前端阶段/角色实时可见
        self.emit(
            {
                "type": "agent_delta",
                "role": "coordinator",
                "kind": "reasoning",
                "text": "正在拆解问题并生成派发计划…（本项目 LLM 非流式，计划完成后一次性给出）",
            }
        )
        resp = await self.ask_llm(
            [
                {"role": "system", "content": COORDINATOR_PROMPT},
                {"role": "user", "content": self.question},
            ]
        )
        msg = self._message(resp)
        raw = (msg.get("content") or "") if msg else ""
        if resp is None:
            self.emit(
                {
                    "type": "notice",
                    "message": "协调模型不可用（未配置 / 超时 / 不可达），已改用内置分解规则；"
                               "本次派发不是模型决策，后续各智能体仍真实调用工具与模型",
                }
            )
        try:
            self.plan = parse_plan(raw)
        except (ValueError, json.JSONDecodeError) as exc:
            self.plan = default_plan()
            self.plan_source = "rule"
            self.termination_reason = "plan_fallback"
            self.emit(
                {
                    "type": "notice",
                    "message": f"协调 Agent 的计划无法解析（{exc}），已改用内置分解规则；"
                               "本次派发不是模型决策，后续各智能体仍真实调用工具与模型",
                }
            )
        self.emit(
            {
                "type": "plan",
                "scenario": self.plan["scenario"],
                "source": self.plan_source,
                "assignments": [
                    {
                        "role": a["role"],
                        "name": WORKER_ROLES[a["role"]]["name"],
                        "task": a["task"],
                        "depends_on": a["depends_on"],
                        "tools": WORKER_ROLES[a["role"]]["tools"],
                    }
                    for a in self.plan["assignments"]
                ],
            }
        )
        self.steps.append(
            {
                "seq": 0, "role": "coordinator", "name": "协调 Agent", "phase": "plan",
                "task": self.question, "depends_on": "",
                "status": "success" if self.plan_source == "model" else "failed",
                "tool_trace": "[]",
                "result_brief": json.dumps(self.plan, ensure_ascii=False)[:MAX_SUMMARY_CHARS],
                "citations": "[]",
                "error": "" if self.plan_source == "model" else "计划解析失败，已降级为内置规则",
                "elapsed_ms": self.elapsed_ms(),
            }
        )

    async def _worker(self, assignment: dict) -> dict:
        role = assignment["role"]
        meta = WORKER_ROLES[role]
        deps = assignment["depends_on"]
        t0 = time.perf_counter()
        self.emit(
            {
                "type": "agent_start", "role": role, "name": meta["name"],
                "task": assignment["task"], "tools": meta["tools"], "depends_on": deps,
            }
        )

        injected = ""
        for dep in deps:
            entry = self.blackboard.get(dep)
            if entry:
                injected += (
                    f"\n\n## 来自「{entry['name']}」的共享事实（Agent 间消息）\n"
                    f"{entry['summary']}\n"
                    "你必须据此确定自己的检索词/参数，不要另起炉灶编造场景。"
                )
        system = (
            f"你是「甘谷云路」多智能体协同研判中的{meta['name']}，只负责：{meta['duty']}。\n"
            "先调用你专属的工具取真实数据，再基于工具真实返回输出结论。\n"
            "严禁编造条号、数值或结论；工具失败或无权限就如实写「未取到」，不要说成「没有」。\n"
            "不要回答不属于你职责范围的内容。" + injected
        )
        if role == "weather_agent":
            system += (
                f'\n若任务未明确城市，统一用 city="{DEFAULT_CITY}" 作为默认查询地点，'
                f"并在结论里注明「默认地点：{DEFAULT_CITY}」；不要因为缺地点就放弃调用工具。"
            )
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": assignment["task"]},
        ]
        trace: list[dict] = []
        citations: list[dict] = []
        ok = True
        err = ""
        summary = ""

        try:
            schemas = role_schemas(role, self.user_role)
            resp = await self.ask_llm(messages, tools=schemas)
            msg = self._message(resp)
            if msg is None:
                raise RuntimeError("模型返回为空或不可用（未配置 / 超时 / 不可达）")

            tool_calls = msg.get("tool_calls") or []
            if not tool_calls:
                # 模型没调工具 = 本角色没拿到真实事实，如实标注，不伪造
                ok = False
                err = "模型未调用工具，本角色未取到真实数据"
                summary = (msg.get("content") or err)[:MAX_SUMMARY_CHARS]
            else:
                messages.append(_assistant_tool_msg(msg))
                for tc in tool_calls[:MAX_TOOLS_PER_AGENT]:
                    fn = tc.get("function") or {}
                    name = str(fn.get("name") or "").strip()
                    raw_args = fn.get("arguments")
                    if isinstance(raw_args, dict):
                        args = raw_args
                    else:
                        try:
                            args = json.loads(raw_args or "{}")
                        except (json.JSONDecodeError, TypeError):
                            args = {}
                    if not isinstance(args, dict):
                        args = {}
                    # 防御：即便模型越界选了别的工具，也拒绝执行，保证角色工具集隔离
                    if name not in meta["tools"]:
                        result = {"error": f"工具 {name} 不在本角色（{meta['name']}）的工具集内，已拒绝"}
                    else:
                        result = await self.tool(name, args)
                    self.tool_calls += 1
                    t_ok, t_err = tool_state(result)
                    citations.extend(extract_citations(name, result))
                    brief = " ".join(
                        json.dumps(result, ensure_ascii=False, default=str).split()
                    )[:160]
                    red = redact_args(args)
                    trace.append(
                        {
                            "name": name, "args": red, "ok": t_ok,
                            "brief": brief, "error": (t_err or "")[:200],
                        }
                    )
                    self.emit(
                        {
                            "type": "agent_tool", "role": role, "name": name,
                            "args": red, "ok": t_ok, "brief": brief,
                        }
                    )
                    if not t_ok:
                        ok = False
                        err = f"工具 {name} 未取到事实：{brief}"
                    # tool 消息同时带 tool_call_id（OpenAI 兼容）与 tool_name（Ollama 通道）
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tc.get("id") or f"call_{name}",
                            "tool_name": name,
                            "content": json.dumps(result, ensure_ascii=False, default=str),
                        }
                    )
                # 非流式：生成结论前再推一条推理状态，前端实时区不会一片空白
                self.emit(
                    {
                        "type": "agent_delta", "role": role, "kind": "reasoning",
                        "text": f"已获取 {len(trace)} 条工具事实，正在归纳结论…（非流式输出）",
                    }
                )
                messages.append(
                    {
                        "role": "user",
                        "content": "请基于上面的工具真实返回，用不超过 150 字写出你的结论要点："
                                   "只写取到的事实与关键数值；失败项明确写「未取到」；"
                                   "若有规范条文，原样写出《规范名》第X条。",
                    }
                )
                resp2 = await self.ask_llm(messages, timeout=60)
                msg2 = self._message(resp2)
                summary = ((msg2.get("content") or "") if msg2 else "").strip()
                if not summary:
                    summary = "（模型未生成结论）"
                    ok = False
        except Exception as exc:  # noqa: BLE001 - 单个角色失败不影响其他角色
            ok = False
            err = f"{type(exc).__name__}: {exc}"[:400]
            summary = f"本角色执行失败，未取到数据：{err}"

        entry = {
            "role": role,
            "name": meta["name"],
            "summary": summary[:MAX_SUMMARY_CHARS],
            "ok": ok,
            "derived_from": deps,
            "citations": citations,
        }
        self.blackboard[role] = entry
        self.all_citations.extend(citations)
        elapsed = int((time.perf_counter() - t0) * 1000)

        self.emit(
            {
                "type": "agent_done", "role": role, "name": meta["name"],
                "ok": ok, "summary": entry["summary"], "elapsed_ms": elapsed,
                "tool_calls": len(trace), "citations": citations,
            }
        )
        self.emit(
            {
                "type": "blackboard",
                "entries": [
                    {
                        "role": r, "name": e["name"], "summary": e["summary"],
                        "ok": e["ok"], "derived_from": e["derived_from"],
                    }
                    for r, e in self.blackboard.items()
                ],
            }
        )
        return {
            "seq": len(self.steps) + 1, "role": role, "name": meta["name"], "phase": "work",
            "task": assignment["task"], "depends_on": ",".join(deps),
            "status": "success" if ok else "failed",
            "tool_trace": json.dumps(trace, ensure_ascii=False),
            "result_brief": entry["summary"],
            "citations": json.dumps(citations, ensure_ascii=False),
            "error": err, "elapsed_ms": elapsed,
        }

    async def _run_wave(self, assignments: list[dict]) -> None:
        if not assignments:
            return
        results = await asyncio.gather(
            *(self._worker(a) for a in assignments), return_exceptions=True
        )
        for assignment, res in zip(assignments, results):
            if isinstance(res, BaseException):
                role = assignment["role"]
                name = WORKER_ROLES[role]["name"]
                err = f"{type(res).__name__}: {res}"[:400]
                self.blackboard[role] = {
                    "role": role, "name": name, "ok": False,
                    "summary": f"本角色异常，未取到数据：{err}",
                    "derived_from": assignment["depends_on"], "citations": [],
                }
                self.steps.append(
                    {
                        "seq": len(self.steps) + 1, "role": role, "name": name, "phase": "work",
                        "task": assignment["task"], "depends_on": ",".join(assignment["depends_on"]),
                        "status": "failed", "tool_trace": "[]",
                        "result_brief": self.blackboard[role]["summary"], "citations": "[]",
                        "error": err, "elapsed_ms": 0,
                    }
                )
            else:
                self.steps.append(res)
        # 并发写入时各角色读到的 len(steps) 相同，收集完后统一按真实顺序重排
        for i, step in enumerate(self.steps):
            step["seq"] = i

    async def _reviewer(self) -> None:
        self.emit({"type": "stage", "phase": "review", "label": "审核汇总 Agent 正在裁决并生成答复"})
        self.emit(
            {
                "type": "agent_delta", "role": "reviewer", "kind": "reasoning",
                "text": "正在核对共享事实板、失败项与引用，准备生成最终研判…（非流式输出）",
            }
        )
        lines = [f"用户问题：{self.question}", "", "共享事实板（各智能体真实产出）："]
        for role, e in self.blackboard.items():
            state = "成功" if e["ok"] else "失败 / 信息不足"
            derived = f"；输入依赖：{','.join(e['derived_from'])}" if e["derived_from"] else ""
            lines.append(f"- 【{e['name']} / {role}】状态：{state}{derived}\n  {e['summary']}")
        cites: dict[str, dict] = {}
        for c in self.all_citations:
            cites.setdefault(f"{c.get('spec')}|{c.get('article_no')}|{c.get('chunk_index')}", c)
        if cites:
            lines.append("\n真实检索到的条文引用：")
            for c in list(cites.values())[:8]:
                lines.append(f"- 《{c.get('spec')}》{c.get('article_no')}")

        self.emit(
            {"type": "stage", "phase": "answer", "label": "审核汇总 Agent 正在输出最终研判"}
        )
        resp = await self.ask_llm(
            [
                {"role": "system", "content": REVIEWER_PROMPT},
                {"role": "user", "content": "\n".join(lines)},
            ],
            # 汇总输入长、输出长，慢模型单次生成可能超过常规 cfg.timeout，
            # 这里放宽到 90s（仍受协同总时限约束）
            timeout=90,
        )
        final_msg = self._message(resp)
        self.final_answer = ((final_msg.get("content") or "") if final_msg else "").strip()
        if not self.final_answer:
            raise RuntimeError("审核汇总 Agent 未生成答复（模型不可用或返回为空）")
        # 非流式：整段结论切成小片下发，前端 answer 逐片追加，边收边显示
        for chunk in _chunks(self.final_answer):
            self.emit({"type": "answer", "content": chunk})
        self.steps.append(
            {
                "seq": len(self.steps), "role": "reviewer", "name": "审核汇总 Agent", "phase": "review",
                "task": "汇总各智能体结论、校验失败项与引用、生成最终答复", "depends_on": "",
                "status": "success", "tool_trace": "[]",
                "result_brief": self.final_answer[:MAX_SUMMARY_CHARS],
                "citations": json.dumps(list(cites.values()), ensure_ascii=False),
                "error": "", "elapsed_ms": self.elapsed_ms(),
            }
        )

    async def run(self) -> dict:
        self.emit({"type": "stage", "phase": "start", "label": "多智能体协同研判已启动"})
        await self._coordinator()
        assigns = self.plan["assignments"]
        wave1 = [a for a in assigns if not a["depends_on"]]
        wave2 = [a for a in assigns if a["depends_on"]]
        self.emit(
            {"type": "stage", "phase": "work", "label": f"第一批并行执行 {len(wave1)} 个智能体"}
        )
        await self._run_wave(wave1)
        if wave2:
            self.emit(
                {
                    "type": "stage", "phase": "work",
                    "label": f"第二批执行 {len(wave2)} 个智能体（读取共享事实板）",
                }
            )
            await self._run_wave(wave2)
        await self._reviewer()

        failed = [s for s in self.steps if s["status"] == "failed"]
        if failed:
            self.status = "partial"
        cites: dict[str, dict] = {}
        for c in self.all_citations:
            cites.setdefault(f"{c.get('spec')}|{c.get('article_no')}|{c.get('chunk_index')}", c)
        return {
            "plan": self.plan,
            "plan_source": self.plan_source,
            "blackboard": {
                r: {k: v for k, v in e.items() if k != "citations"}
                for r, e in self.blackboard.items()
            },
            "steps": self.steps,
            "final_answer": self.final_answer,
            "status": self.status,
            "termination_reason": self.termination_reason,
            "error": self.error,
            "tool_calls": self.tool_calls,
            "citations": list(cites.values()),
        }
