"""Agentic RAG：让 Agent 自主驱动 RAG 的完整流程。

与普通 RAG 的区别：
  普通 RAG = 用户提问 → 静态检索 → 静态生成（一次调用结束）
  Agentic RAG = Agent 先分析 → 规划检索策略 → 多查询迭代 → 评估召回质量 → 重排 → 再评估 → 生成

与普通 Agent 的区别：
  普通 Agent 对 RAG 工具是"盲"的，每次 search_knowledge 都是独立调用；
  Agentic RAG 把检索的各个环节拆解成 Agent 可编排的细粒度步骤，
  Agent 可以根据上一轮检索结果自主决定：要不要改写查询、要不要再查一次、要不要结合路况数据交叉验证。
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import LLMConfig, settings
from app.services import knowledge, llm

logger = logging.getLogger("agentic_rag")


@dataclass
class RAGStep:
    step_index: int
    action: str
    input_data: dict = field(default_factory=dict)
    output_data: dict = field(default_factory=dict)
    latency_ms: int = 0
    notes: str = ""


def _rag_tool_specs() -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": "rag_decompose",
                "description": (
                    "把复合问题拆成 2-4 个独立子查询，每个子查询聚焦一个维度。"
                    "例如 '沥青路面裂缝怎么修，依据什么规范' 拆成 "
                    "'沥青路面裂缝 处治方法' 和 '沥青路面裂缝 规范条文'。"
                    "在用户问题明显包含多个意图时调用，单一问题不需要拆。"
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "question": {"type": "string", "description": "用户原始完整问题"},
                    },
                    "required": ["question"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "rag_retrieve",
                "description": (
                    "知识库混合检索（BM25 + 向量），返回 top_k 个最相关片段。"
                    "这是 Agentic RAG 的核心检索动作；可以对同一个问题多次调用（不同关键词），"
                    "也可以对 rag_decompose 拆出的每个子查询分别调用。"
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "检索关键词或问题"},
                        "top_k": {"type": "integer", "description": "返回条数 1-10，默认 5", "minimum": 1, "maximum": 10},
                        "distress_type": {
                            "type": "string",
                            "description": "可选病害类型，提供后检索会加权匹配对应条文",
                            "enum": ["裂缝类", "坑槽", "车辙", "松散", "沉陷", "泛油", "修补不良", "其他"],
                        },
                    },
                    "required": ["query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "rag_evaluate",
                "description": (
                    "评估上一轮检索结果的召回质量，判断是否需要改写关键词再查。"
                    "返回 quality(good/ok/poor)、need_more(是否需要补充检索) 和建议。"
                    "每完成一次检索后都应该调用一次，除非检索结果已经明确够用。"
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "question": {"type": "string", "description": "用户原始问题"},
                        "hits_summary": {
                            "type": "string",
                            "description": "上一轮检索命中的片段摘要（前 3 条的 source + score + 截取片段）",
                        },
                    },
                    "required": ["question", "hits_summary"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "rag_rerank",
                "description": (
                    "用 LLM 对候选片段重新排序，过滤掉看似相关实际无关的片段。"
                    "在 rag_retrieve 召回过多（>=8条）或多个子查询的结果合并后调用。"
                    "未配置 LLM 时退化为按原始分数排序。"
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "question": {"type": "string", "description": "用户原始问题"},
                        "top_n": {"type": "integer", "description": "重排后保留条数 1-10，默认 5", "minimum": 1, "maximum": 10},
                    },
                    "required": ["question"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "rag_generate",
                "description": (
                    "基于已检索并筛选好的片段生成最终回答。"
                    "回答必须逐条引用片段来源 [1][2]...，资料不足时明确说明。"
                    "这是 Agentic RAG 流程的最后一步——完成检索和评估后再调用。"
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "question": {"type": "string", "description": "用户原始问题"},
                    },
                    "required": ["question"],
                },
            },
        },
    ]


class AgenticRAG:
    def __init__(self, db: Session, cfg: LLMConfig):
        self.db = db
        self.cfg = cfg
        self.steps: list[RAGStep] = []
        self.hit_pool: dict[str, dict] = {}
        self.answer = ""
        self.citations: list[dict] = []
        self.status = 1
        self.budget = max(settings.agent_llm_total_timeout, 30)
        self.llm_calls = 0
        self.started = 0.0

    def _record(self, action: str, input_data: dict, output_data: dict, latency_ms: int, notes: str = "") -> None:
        self.steps.append(
            RAGStep(
                step_index=len(self.steps) + 1,
                action=action,
                input_data=input_data,
                output_data=output_data,
                latency_ms=latency_ms,
                notes=notes,
            )
        )

    def _retrieve(self, query: str, top_k: int = 5, distress_type: str | None = None) -> list[dict]:
        t0 = time.perf_counter()
        hits = knowledge.search(self.db, query, top_k, distress_type)
        latency = int((time.perf_counter() - t0) * 1000)
        for hit in hits:
            key = hit["chunk_no"]
            existing = self.hit_pool.get(key)
            if not existing or hit["score"] > existing.get("score", 0):
                self.hit_pool[key] = hit
        self._record(
            "rag_retrieve",
            {"query": query, "top_k": top_k, "distress_type": distress_type},
            {"hit_count": len(hits), "pool_size": len(self.hit_pool), "top_scores": [h["score"] for h in hits[:5]]},
            latency,
        )
        return hits

    def _evaluate(self, question: str) -> dict:
        t0 = time.perf_counter()
        all_hits = sorted(self.hit_pool.values(), key=lambda h: h["score"], reverse=True)
        result = knowledge.evaluate_recall(question, all_hits)
        latency = int((time.perf_counter() - t0) * 1000)
        self._record("rag_evaluate", {"question": question}, result, latency)
        return result

    def _rerank(self, question: str, top_n: int = 5) -> list[dict]:
        t0 = time.perf_counter()
        all_hits = sorted(self.hit_pool.values(), key=lambda h: h["score"], reverse=True)
        reranked = knowledge.llm_rerank(self.db, question, all_hits, cfg=self.cfg, top_n=top_n)
        latency = int((time.perf_counter() - t0) * 1000)
        self._record(
            "rag_rerank",
            {"question": question, "top_n": top_n},
            {"input_count": len(all_hits), "output_count": len(reranked)},
            latency,
        )
        for hit in reranked:
            self.hit_pool[hit["chunk_no"]] = hit
        return reranked

    def _generate(self, question: str) -> dict:
        t0 = time.perf_counter()
        all_hits = sorted(self.hit_pool.values(), key=lambda h: h.get("rerank_score", h.get("score", 0)), reverse=True)
        good_hits = [
            h for h in all_hits
            if h.get("rerank_score", h.get("score", 0)) >= settings.rag_min_score
            and knowledge._lexical_coverage(knowledge.rewrite_query(question), h.get("content", "")) >= 0.10
        ]
        if not good_hits:
            latency = int((time.perf_counter() - t0) * 1000)
            self._record(
                "rag_generate",
                {"question": question},
                {"answer": "现有资料不足以回答该问题。", "refused": True, "good_hits": 0, "pool_size": len(all_hits)},
                latency,
                notes="召回质量不达标，拒绝生成以避免伪造引用",
            )
            return {"answer": "现有资料不足以回答该问题。检索未命中足够相关的片段。", "citations": [], "refused": True}

        citations = [
            {
                "index": i + 1,
                "chunk_no": hit["chunk_no"],
                "source": hit["source_name"],
                "doc_code": hit.get("doc_code"),
                "clause_no": hit.get("clause_no"),
                "page_no": hit.get("page_no"),
                "score": hit.get("rerank_score", hit.get("score", 0)),
                "quote": (hit.get("content") or "")[:160],
            }
            for i, hit in enumerate(good_hits)
        ]
        context = knowledge.build_context(good_hits)
        response = llm.chat(
            self.cfg,
            [
                {"role": "system", "content": knowledge.SYSTEM_PROMPT},
                {"role": "user", "content": f"资料：\n{context}\n\n问题：{question}"},
            ],
            temperature=0,
            timeout=min(float(self.cfg.timeout), 20),
        )
        content = ""
        if response:
            content = ((response.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        latency = int((time.perf_counter() - t0) * 1000)
        result = {
            "answer": content.strip() if content else "",
            "citations": citations,
            "good_hits_count": len(good_hits),
            "mode": "llm" if content else "extractive_fallback",
        }
        self._record("rag_generate", {"question": question}, result, latency)
        return result

    def run(self, question: str, max_steps: int = 6) -> dict:
        self.started = time.perf_counter()
        rag_tools = _rag_tool_specs()
        messages: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": (
                    "你是一个专业的道路养护知识库问答 Agent，自主驱动 RAG 全流程。\n"
                    "工作流程（可迭代）：\n"
                    "1. 分析用户问题，判断是否需要拆成多个子查询（rag_decompose）\n"
                    "2. 对每个子查询或改写后的关键词执行检索（rag_retrieve）\n"
                    "3. 每次检索后评估召回质量（rag_evaluate），need_more=true 则改写关键词再检索\n"
                    "4. 检索完成后重排（rag_rerank）过滤噪音\n"
                    "5. 最后生成回答（rag_generate），必须引用来源\n"
                    "关键约束：\n"
                    "- 不要跳过 rag_evaluate——它会告诉你召回够不够\n"
                    "- 不要重复检索完全相同的 query\n"
                    "- 如果多次检索后 quality 仍为 poor，直接调用 rag_generate，让系统基于已有片段给出诚实回答\n"
                    "- 最终回答不超过 300 字，先结论再依据，引用标注来源"
                ),
            },
            {"role": "user", "content": question},
        ]
        max_loops = max(max_steps, 3)
        last_action = ""

        for loop in range(1, max_loops + 1):
            remaining = self.budget - (time.perf_counter() - self.started)
            if remaining <= 3:
                logger.info("agentic_rag 预算用尽，强制生成最后回答")
                break

            response = llm.chat(
                self.cfg, messages, tools=rag_tools, temperature=0, timeout=min(float(self.cfg.timeout), remaining)
            )
            self.llm_calls += 1
            if not response:
                logger.warning("agentic_rag 第 %d 轮模型无响应", loop)
                break

            message = (response.get("choices") or [{}])[0].get("message") or {}
            tool_calls = message.get("tool_calls") or []
            content = (message.get("content") or "").strip()

            if not tool_calls:
                if content:
                    self.answer = content
                    self.status = 0
                break

            messages.append({"role": "assistant", "content": content or "", "tool_calls": tool_calls})

            for call in tool_calls:
                function = call.get("function") or {}
                name = function.get("name") or ""
                raw_args = function.get("arguments") or "{}"
                try:
                    args = raw_args if isinstance(raw_args, dict) else json.loads(raw_args)
                except json.JSONDecodeError:
                    args = {}

                result_payload = self._dispatch(name, args, question)
                messages.append(
                    {
                        "role": "tool",
                        "tool_name": name,
                        "content": json.dumps(result_payload, ensure_ascii=False, default=str)[:3000],
                    }
                )
                last_action = name

            if loop >= max_loops - 1 and len(self.hit_pool) >= 3 and last_action != "rag_generate":
                logger.info("agentic_rag 触发安全兜底：检索已充分，强制生成")
                gen = self._generate(question)
                self.answer = gen["answer"]
                self.citations = gen["citations"]
                self.status = 0 if gen.get("answer") and not gen.get("refused") else 1
                break

        if not self.answer:
            if self.hit_pool:
                gen = self._generate(question)
                self.answer = gen.get("answer", "")
                self.citations = gen.get("citations", [])
                self.status = 0 if self.answer and not gen.get("refused") else 1
            else:
                self.answer = "知识库暂无可检索内容，请先上传资料。"
                self.status = 1

        total_ms = int((time.perf_counter() - self.started) * 1000)
        return {
            "mode": "agentic_rag",
            "answer": self.answer,
            "citations": self.citations,
            "status": self.status,
            "steps_count": len(self.steps),
            "steps": [
                {
                    "step_index": s.step_index,
                    "action": s.action,
                    "input": s.input_data,
                    "output": s.output_data,
                    "latency_ms": s.latency_ms,
                    "notes": s.notes,
                }
                for s in self.steps
            ],
            "plan_meta": {
                "model": self.cfg.model,
                "provider": llm.provider(self.cfg),
                "llm_calls": self.llm_calls,
                "total_ms": total_ms,
                "hit_pool_size": len(self.hit_pool),
            },
        }

    def _dispatch(self, name: str, args: dict, question: str) -> dict:
        if name == "rag_decompose":
            sub_queries = knowledge.decompose_query(args.get("question") or question)
            self._record(
                "rag_decompose",
                {"question": args.get("question") or question},
                {"sub_queries": sub_queries, "count": len(sub_queries)},
                0,
            )
            return {"sub_queries": sub_queries}

        if name == "rag_retrieve":
            query = args.get("query") or question
            top_k = min(max(int(args.get("top_k") or 5), 1), 10)
            distress = args.get("distress_type")
            hits = self._retrieve(query, top_k, distress)
            summary = [
                {"chunk_no": h["chunk_no"], "source": h["source_name"], "score": h["score"],
                 "excerpt": (h.get("content") or "")[:120]}
                for h in hits
            ]
            return {"hits": summary, "count": len(hits), "pool_total": len(self.hit_pool)}

        if name == "rag_evaluate":
            q = args.get("question") or question
            result = self._evaluate(q)
            return result

        if name == "rag_rerank":
            q = args.get("question") or question
            top_n = min(max(int(args.get("top_n") or 5), 1), 10)
            reranked = self._rerank(q, top_n)
            return {
                "reranked": [
                    {"chunk_no": h["chunk_no"], "source": h["source_name"],
                     "rerank_score": h.get("rerank_score", h.get("score", 0)),
                     "llm_relevant": h.get("llm_relevant", None)}
                    for h in reranked
                ],
                "count": len(reranked),
            }

        if name == "rag_generate":
            q = args.get("question") or question
            gen = self._generate(q)
            return gen

        return {"error": f"未知工具 {name}"}