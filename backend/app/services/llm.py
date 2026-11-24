"""大模型接入（按链路独立配置）：RAG 与 Agent 各用自己的 LLMConfig。

一个 LLMConfig 支持两种通道：
- ollama：原生 /api/chat（think:false），适合本地 qwen3 系列；
- openai_compatible：/chat/completions（DashScope、vLLM、LM Studio、云端）。

统一返回 OpenAI 风格结构，上层不需要感知供应商差异：
    {"choices": [{"message": {"role": "assistant", "content": str, "tool_calls": [...]}}], ...}
"""
from __future__ import annotations

import json
import logging
import time
from typing import Any

import httpx

from app.core.config import LLMConfig

logger = logging.getLogger("llm")

HEALTH_PROMPT = "请只回复两个字：正常"


def available(cfg: LLMConfig) -> bool:
    return cfg.enabled


def provider(cfg: LLMConfig) -> str:
    """归一化通道名：ollama / openai_compatible。"""
    raw = (cfg.provider or "").strip().lower()
    if raw in {"ollama"}:
        return "ollama"
    if raw in {"openai", "openai_compatible", "dashscope", "vllm", "compatible"}:
        return "openai_compatible"
    base = (cfg.base_url or "").lower()
    return "ollama" if ("11434" in base or "ollama" in base) else "openai_compatible"


def _messages_for_ollama(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    converted: list[dict[str, Any]] = []
    for message in messages:
        item: dict[str, Any] = {"role": message.get("role"), "content": message.get("content") or ""}
        if message.get("tool_calls"):
            calls = []
            for call in message["tool_calls"]:
                function = call.get("function") or {}
                arguments = function.get("arguments")
                if isinstance(arguments, str):
                    try:
                        arguments = json.loads(arguments)
                    except json.JSONDecodeError:
                        arguments = {}
                calls.append({"function": {"name": function.get("name"), "arguments": arguments or {}}})
            item["tool_calls"] = calls
        if message.get("role") == "tool":
            item["tool_name"] = message.get("tool_name") or message.get("name") or ""
        converted.append(item)
    return converted


def _normalize_ollama(data: dict[str, Any], model: str) -> dict[str, Any]:
    message = data.get("message") or {}
    tool_calls = []
    for index, call in enumerate(message.get("tool_calls") or [], start=1):
        function = call.get("function") or {}
        arguments = function.get("arguments")
        if isinstance(arguments, str):
            arguments_text = arguments
        else:
            arguments_text = json.dumps(arguments or {}, ensure_ascii=False)
        tool_calls.append(
            {
                "id": call.get("id") or f"call_{index}",
                "type": "function",
                "function": {"name": function.get("name"), "arguments": arguments_text},
            }
        )
    return {
        "id": f"chatcmpl-{int(time.time() * 1000)}",
        "object": "chat.completion",
        "model": data.get("model") or model,
        "provider": "ollama",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": message.get("content") or "",
                    "tool_calls": tool_calls,
                },
                "finish_reason": "tool_calls" if tool_calls else "stop",
            }
        ],
        "usage": {
            "prompt_tokens": data.get("prompt_eval_count"),
            "completion_tokens": data.get("eval_count"),
            "total_ms": round((data.get("total_duration") or 0) / 1_000_000, 1) or None,
        },
    }


def _ollama_chat(
    cfg: LLMConfig,
    messages: list[dict[str, Any]],
    tools: list[dict] | None,
    temperature: float,
    timeout: float,
) -> dict | None:
    payload: dict[str, Any] = {
        "model": cfg.model,
        "messages": _messages_for_ollama(messages),
        "stream": False,
        "think": False,
        "keep_alive": "10m",
        "options": {"temperature": temperature, "num_predict": 384},
    }
    if tools:
        payload["tools"] = tools
    try:
        response = httpx.post(f"{cfg.base_url.rstrip('/')}/api/chat", json=payload, timeout=timeout)
        response.raise_for_status()
        return _normalize_ollama(response.json(), cfg.model)
    except httpx.TimeoutException:
        logger.warning("[%s] Ollama 调用超时（>%.0fs）", cfg.label, timeout)
        return None
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("[%s] Ollama 调用失败：%s", cfg.label, exc)
        return None


def _openai_chat(
    cfg: LLMConfig,
    messages: list[dict[str, Any]],
    tools: list[dict] | None,
    temperature: float,
    timeout: float,
    enable_thinking: bool | None = None,
) -> dict | None:
    payload: dict[str, Any] = {
        "model": cfg.model,
        "messages": messages,
        "temperature": temperature,
    }
    # DashScope 的 Qwen3 系列默认开启思考链，RAG 场景会额外消耗 60~80s。
    # 仅对 qwen3 模型透传该开关，避免影响其它兼容接口。
    if enable_thinking is not None and "qwen3" in (cfg.model or "").lower():
        payload["enable_thinking"] = bool(enable_thinking)
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    headers = {"Content-Type": "application/json"}
    if cfg.api_key:
        headers["Authorization"] = f"Bearer {cfg.api_key}"
    try:
        response = httpx.post(
            f"{cfg.base_url.rstrip('/')}/chat/completions",
            json=payload,
            headers=headers,
            timeout=timeout,
        )
        response.raise_for_status()
        data = response.json()
        data.setdefault("provider", "openai_compatible")
        return data
    except httpx.TimeoutException:
        logger.warning("[%s] %s 调用超时（>%.0fs）", cfg.label, cfg.model, timeout)
        return None
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("[%s] %s 调用失败：%s", cfg.label, cfg.model, exc)
        return None


def chat(
    cfg: LLMConfig,
    messages: list[dict[str, Any]],
    tools: list[dict] | None = None,
    temperature: float = 0.1,
    timeout: float | None = None,
    enable_thinking: bool | None = None,
) -> dict | None:
    """统一对话入口；未配置 / 超时 / 不可达 / 返回异常一律返回 None，由上层降级。

    enable_thinking=False 用于 Qwen3 等默认开启思考链的模型，RAG 问答可显著降延迟。
    """
    if not cfg.enabled:
        return None
    limit = float(timeout if timeout is not None else cfg.timeout)
    if provider(cfg) == "ollama":
        return _ollama_chat(cfg, messages, tools, temperature, limit)
    return _openai_chat(cfg, messages, tools, temperature, limit, enable_thinking)


def _merge_delta_calls(agg: dict[int, dict], deltas: list[dict]) -> None:
    """按 index 合并流式 tool_calls 分片（arguments 是逐字符下发的字符串）。"""
    for item in deltas or []:
        idx = int(item.get("index") or 0)
        slot = agg.setdefault(
            idx, {"id": None, "type": "function", "function": {"name": "", "arguments": ""}}
        )
        if item.get("id"):
            slot["id"] = item["id"]
        fn = item.get("function") or {}
        if fn.get("name"):
            slot["function"]["name"] += fn["name"]
        if fn.get("arguments"):
            slot["function"]["arguments"] += fn["arguments"]


def chat_stream(
    cfg: LLMConfig,
    messages: list[dict[str, Any]],
    tools: list[dict] | None = None,
    temperature: float = 0.1,
    timeout: float | None = None,
):
    """真·token 级流式对话：逐帧 yield 增量事件，最后 yield 一条完整响应。

    事件：{"kind": "content"|"reasoning"|"tool_calls"|"done"|"error", ...}
    - content / reasoning：模型逐 token 输出，上层可实时推给前端；
    - tool_calls：工具调用分片，上层按 index 聚合；
    - done：{"response": OpenAI 风格完整响应}，保证不改动原有 function calling 循环；
    - error：流式不可用（超时/网络/服务端不支持 stream），上层应回退到 chat()。
    """
    if not cfg.enabled:
        yield {"kind": "error", "message": "模型链路未启用"}
        return
    limit = float(timeout if timeout is not None else cfg.timeout)
    is_ollama = provider(cfg) == "ollama"
    headers = {"Content-Type": "application/json"}
    if cfg.api_key:
        headers["Authorization"] = f"Bearer {cfg.api_key}"
    if is_ollama:
        url = f"{cfg.base_url.rstrip('/')}/api/chat"
        payload: dict[str, Any] = {
            "model": cfg.model,
            "messages": _messages_for_ollama(messages),
            "stream": True,
            "think": False,
            "keep_alive": "10m",
            "options": {"temperature": temperature, "num_predict": 384},
        }
    else:
        url = f"{cfg.base_url.rstrip('/')}/chat/completions"
        payload = {
            "model": cfg.model,
            "messages": messages,
            "temperature": temperature,
            "stream": True,
        }
    if tools:
        payload["tools"] = tools
        if not is_ollama:
            payload["tool_choice"] = "auto"

    content_parts: list[str] = []
    reasoning_parts: list[str] = []
    agg_calls: dict[int, dict] = {}
    ollama_calls: list[dict] = []
    finish_reason: str | None = None
    try:
        with httpx.stream(
            "POST", url, json=payload, headers=headers, timeout=httpx.Timeout(limit)
        ) as response:
            response.raise_for_status()
            for raw in response.iter_lines():
                line = (raw or "").strip()
                if not line:
                    continue
                if is_ollama:
                    try:
                        chunk = json.loads(line)
                    except ValueError:
                        continue
                    if chunk.get("error"):
                        raise RuntimeError(str(chunk["error"]))
                    message = chunk.get("message") or {}
                    content = message.get("content") or ""
                    if content:
                        content_parts.append(content)
                        yield {"kind": "content", "delta": content}
                    reasoning = message.get("thinking") or message.get("reasoning") or ""
                    if reasoning:
                        reasoning_parts.append(reasoning)
                        yield {"kind": "reasoning", "delta": reasoning}
                    if message.get("tool_calls"):
                        ollama_calls = message["tool_calls"]
                        yield {"kind": "tool_calls", "deltas": ollama_calls}
                    if chunk.get("done"):
                        break
                else:
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except ValueError:
                        continue
                    choice = (chunk.get("choices") or [{}])[0]
                    delta = choice.get("delta") or {}
                    content = delta.get("content") or ""
                    if content:
                        content_parts.append(content)
                        yield {"kind": "content", "delta": content}
                    reasoning = delta.get("reasoning_content") or delta.get("reasoning") or ""
                    if reasoning:
                        reasoning_parts.append(reasoning)
                        yield {"kind": "reasoning", "delta": reasoning}
                    if delta.get("tool_calls"):
                        _merge_delta_calls(agg_calls, delta["tool_calls"])
                        yield {"kind": "tool_calls", "deltas": delta["tool_calls"]}
                    if choice.get("finish_reason"):
                        finish_reason = choice["finish_reason"]
    except (httpx.HTTPError, httpx.TimeoutException, ValueError, RuntimeError) as exc:
        logger.warning("[%s] 流式调用失败，上层将回退非流式：%s", cfg.label, exc)
        yield {"kind": "error", "message": str(exc)}
        return

    if is_ollama:
        normalized = _normalize_ollama(
            {
                "model": cfg.model,
                "message": {
                    "content": "".join(content_parts),
                    "tool_calls": ollama_calls,
                },
            },
            cfg.model,
        )
        yield {"kind": "done", "response": normalized}
        return
    tool_calls = [agg_calls[key] for key in sorted(agg_calls)]
    for index, call in enumerate(tool_calls):
        call["id"] = call.get("id") or f"call_{index + 1}"
        call["type"] = "function"
    yield {
        "kind": "done",
        "response": {
            "id": f"chatcmpl-{int(time.time() * 1000)}",
            "object": "chat.completion",
            "model": cfg.model,
            "provider": "openai_compatible",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": "".join(content_parts),
                        "tool_calls": tool_calls,
                    },
                    "finish_reason": finish_reason or ("tool_calls" if tool_calls else "stop"),
                }
            ],
        },
    }


def _ollama_models(cfg: LLMConfig, timeout: float = 5.0) -> tuple[bool, list[str], str]:
    try:
        response = httpx.get(f"{cfg.base_url.rstrip('/')}/api/tags", timeout=timeout)
        response.raise_for_status()
        names = [item.get("name", "") for item in (response.json().get("models") or [])]
        return True, names, ""
    except httpx.TimeoutException:
        return False, [], "探活超时"
    except (httpx.HTTPError, ValueError) as exc:
        return False, [], f"探活失败：{exc}"


def _model_in_list(model: str, names: list[str]) -> bool:
    if model in names:
        return True
    short = model.split(":")[0]
    return any(name.split(":")[0] == short for name in names)


def _deep_probe(cfg: LLMConfig, timeout: float) -> tuple[str, str | None, str]:
    """返回 (错误类型, 回复文本, 错误详情)；错误类型为空表示成功。"""
    try:
        if provider(cfg) == "ollama":
            payload = {
                "model": cfg.model,
                "messages": [{"role": "user", "content": HEALTH_PROMPT}],
                "stream": False,
                "think": False,
                "keep_alive": "10m",
                "options": {"temperature": 0, "num_predict": 8},
            }
            response = httpx.post(f"{cfg.base_url.rstrip('/')}/api/chat", json=payload, timeout=timeout)
            response.raise_for_status()
            reply = ((response.json().get("message") or {}).get("content") or "").strip()
        else:
            headers = {"Content-Type": "application/json"}
            if cfg.api_key:
                headers["Authorization"] = f"Bearer {cfg.api_key}"
            response = httpx.post(
                f"{cfg.base_url.rstrip('/')}/chat/completions",
                json={
                    "model": cfg.model,
                    "messages": [{"role": "user", "content": HEALTH_PROMPT}],
                    "temperature": 0,
                    "max_tokens": 8,
                },
                headers=headers,
                timeout=timeout,
            )
            response.raise_for_status()
            data = response.json()
            if data.get("error"):
                return "error", None, str(data["error"])[:160]
            reply = ((data.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        return "", reply.strip(), ""
    except httpx.TimeoutException:
        return "timeout", None, f"超过 {int(timeout)}s 未返回"
    except (httpx.HTTPError, ValueError) as exc:
        return "error", None, str(exc)


def health_check(cfg: LLMConfig, deep: bool = True) -> dict:
    """单条链路的可用性自检：配置检查 + 探活 +（可选）轻量补全。"""
    started = time.perf_counter()
    kind = provider(cfg) if cfg.enabled else (cfg.provider or "unconfigured")
    info: dict[str, Any] = {
        "label": cfg.label,
        "configured": cfg.enabled,
        "provider": kind,
        "base_url": cfg.base_url,
        "model": cfg.model,
        "api_key_set": cfg.key_set,
        "api_key_tail": cfg.key_tail,
        "deep": deep,
        "status": "disabled",
        "probe_ms": 0,
        "reply": None,
        "available_models": [],
        "message": "",
    }
    if not cfg.enabled:
        info["message"] = f"链路 {cfg.label} 未配置（base_url/model 为空），将使用本地降级能力。"
        return info

    if kind == "openai_compatible" and "dashscope" in cfg.base_url and not cfg.key_set:
        info["status"] = "missing_key"
        info["message"] = (
            "DashScope 未配置 API Key。请设置 AGENT_LLM_API_KEY 或环境变量 DASHSCOPE_API_KEY 后重试。"
        )
        info["probe_ms"] = int((time.perf_counter() - started) * 1000)
        return info

    if kind == "ollama":
        ok, names, error = _ollama_models(cfg)
        info["available_models"] = names
        if not ok:
            info["status"] = "unreachable"
            info["message"] = f"Ollama 服务不可达（{cfg.base_url}）：{error}"
            info["probe_ms"] = int((time.perf_counter() - started) * 1000)
            return info
        if not _model_in_list(cfg.model, names):
            info["status"] = "model_missing"
            info["message"] = (
                f"Ollama 已运行，但未找到模型 {cfg.model}；可用：{', '.join(names) or '（空）'}。"
                f"请先 ollama pull {cfg.model}。"
            )
            info["probe_ms"] = int((time.perf_counter() - started) * 1000)
            return info

    if not deep:
        info["status"] = "ok"
        info["message"] = f"{cfg.model} 探活通过（未做补全测试）"
        info["probe_ms"] = int((time.perf_counter() - started) * 1000)
        return info

    error_kind, reply, detail = _deep_probe(cfg, min(float(cfg.timeout), 30.0))
    info["probe_ms"] = int((time.perf_counter() - started) * 1000)
    info["reply"] = (reply or "")[:80] or None
    if error_kind == "timeout":
        info["status"] = "timeout"
        info["message"] = f"补全测试超时（{detail}），该链路将按配置降级。"
    elif error_kind:
        info["status"] = "error"
        info["message"] = f"补全测试失败：{detail}"
    elif reply:
        info["status"] = "ok"
        info["message"] = f"{cfg.model} 可用（{kind}），探活+补全 {info['probe_ms']} ms。"
    else:
        info["status"] = "empty_reply"
        info["message"] = "模型已响应但内容为空，该链路将降级。"
    return info


def extract_json(content: str) -> dict | None:
    """从模型输出中提取 JSON（允许 ```json 包裹）。"""
    if not content:
        return None
    text = content.strip()
    if "```" in text:
        parts = text.split("```")
        for part in parts:
            body = part.strip()
            if body.startswith("json"):
                body = body[4:].strip()
            if body.startswith("{"):
                text = body
                break
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        return json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
