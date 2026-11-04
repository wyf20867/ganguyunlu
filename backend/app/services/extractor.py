"""巡查文本结构化抽取。

优先调用 RAG 链路的本地模型（默认 Ollama）；未配置或解析失败时使用本地规则抽取器。
两种方式都输出设计文档约定的 8 字段（record_id + 7 业务字段）与控制字段。
"""
from __future__ import annotations

import logging
import re

from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import InspectionRecord
from app.services import knowledge, llm

logger = logging.getLogger("extract")

ROUTE_RE = re.compile(r"(X\d{3})", re.IGNORECASE)
STK_RE = re.compile(r"K?\s*(\d{1,3})\s*[+＋]\s*(\d{1,3})", re.IGNORECASE)
STK_ALT_RE = re.compile(r"(\d{1,3}(?:\.\d+)?)\s*公里\s*(?:(\d{1,3})\s*米)?")
LENGTH_RE = re.compile(r"(?:长|长度)\s*(?:约)?\s*(\d+(?:\.\d+)?)\s*(?:米|m|M)")
WIDTH_RE = re.compile(r"(?:宽|宽度)\s*(?:约)?\s*(\d+(?:\.\d+)?)\s*(?:毫米|mm|MM)")
DEPTH_RE = re.compile(r"(?:深|深度)\s*(?:约)?\s*(\d+(?:\.\d+)?)\s*(?:毫米|mm|MM|厘米|cm|CM)")
AREA_RE = re.compile(r"(?:面积|约)\s*(?:约)?\s*(\d+(?:\.\d+)?)\s*(?:平方米|平米|㎡|m2|M2)")
AREA_ALT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(?:平方米|平米|㎡)")

DISTRESS_KEYWORDS: list[tuple[str, list[str]]] = [
    ("裂缝类", ["裂缝", "开裂", "龟裂", "网裂", "纵向裂缝", "横向裂缝"]),
    ("坑槽", ["坑槽", "坑洞", "坑洼", "坑"]),
    ("车辙", ["车辙", "辙"]),
    ("松散", ["松散", "掉粒", "脱粒", "露骨"]),
    ("沉陷", ["沉陷", "沉降", "凹陷"]),
    ("泛油", ["泛油", "出油"]),
    ("修补不良", ["修补不良", "补丁", "修补层"]),
]
# 与 schemas.QuantityModel 的取值范围保持一致；模型给出越界值时必须收敛为 null，
# 否则会触发 Pydantic 校验异常，让抽取接口直接 500。
QUANTITY_LIMITS: dict[str, float] = {
    "length_m": 10000,
    "width_mm": 1000,
    "area_m2": 10000,
    "depth_mm": 1000,
}

SEVERITY_HEAVY = ["严重", "重度", "大面积", "较深", "深度超过", "不能通行", "塌陷"]
SEVERITY_MEDIUM = ["中等", "较重", "明显", "较宽", "比较严重"]
SEVERITY_LIGHT = ["轻微", "较轻", "不明显", "不严重", "小面积"]

SUGGEST_TEMPLATE = {
    "裂缝类": "裂缝宽度{w}mm，建议灌缝处理后观测30天，雨季前完成",
    "坑槽": "坑槽面积{a}㎡，建议48小时内冷补料临时修复，7日内热补",
    "车辙": "车辙深度{d}mm，建议铣刨罩面，雨季前完成",
    "松散": "路面松散，建议清扫后喷洒沥青再生剂并撒布集料",
    "沉陷": "路基沉陷，建议开挖换填并加强排水，观测30天",
    "泛油": "路面泛油，建议撒布石屑吸附，持续观测",
    "修补不良": "旧修补层脱落，建议凿除后重做并检查基层",
    "其他": "现场核实后按养护规范处置",
}


def _parse_quantity(text: str) -> dict[str, float | None]:
    quantity: dict[str, float | None] = {"length_m": None, "width_mm": None, "area_m2": None, "depth_mm": None}
    if match := LENGTH_RE.search(text):
        quantity["length_m"] = float(match.group(1))
    if match := WIDTH_RE.search(text):
        quantity["width_mm"] = float(match.group(1))
    if match := DEPTH_RE.search(text):
        value = float(match.group(1))
        if "厘米" in match.group(0) or "cm" in match.group(0).lower():
            value *= 10
        quantity["depth_mm"] = value
    if match := AREA_RE.search(text) or AREA_ALT_RE.search(text):
        quantity["area_m2"] = float(match.group(1))
    return quantity


def clean_quantity(raw: object) -> tuple[dict[str, float | None], list[str]]:
    """把模型返回的数量收敛成 schema 能接受的 4 个浮点字段。

    - 非字典（None / 字符串 / 列表）：全部置空；
    - 非数值、负数、超过上限：该字段置空；
    - 返回 (quantity, 被清洗的字段列表)，由调用方标记人工核对，避免静默丢数。
    """
    quantity: dict[str, float | None] = {key: None for key in QUANTITY_LIMITS}
    dropped: list[str] = []
    if not isinstance(raw, dict):
        if raw not in (None, "", {}):
            dropped.extend(QUANTITY_LIMITS)
        return quantity, dropped
    for key, limit in QUANTITY_LIMITS.items():
        value = raw.get(key)
        if value is None or value == "":
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            dropped.append(key)
            continue
        if number != number or number in (float("inf"), float("-inf")) or number < 0 or number > limit:
            dropped.append(key)
            continue
        quantity[key] = number
    return quantity, dropped


def _distress_type(text: str) -> str:
    for name, keywords in DISTRESS_KEYWORDS:
        if any(keyword in text for keyword in keywords):
            return name
    return "其他"


def _severity(text: str) -> tuple[str, bool]:
    if any(keyword in text for keyword in SEVERITY_HEAVY):
        return "重", True
    if any(keyword in text for keyword in SEVERITY_MEDIUM):
        return "中", True
    if any(keyword in text for keyword in SEVERITY_LIGHT):
        return "轻", True
    return "中", False


def _suggestion(distress_type: str, quantity: dict) -> str:
    template = SUGGEST_TEMPLATE.get(distress_type, SUGGEST_TEMPLATE["其他"])
    return template.format(
        w=quantity.get("width_mm") or 3,
        a=quantity.get("area_m2") or 1,
        d=quantity.get("depth_mm") or 10,
    )


def _parse_stk(text: str) -> str | None:
    match = STK_RE.search(text)
    if match:
        km = int(match.group(1))
        offset = int(match.group(2))
        if len(match.group(2)) == 1:
            offset *= 100
        elif len(match.group(2)) == 2:
            offset *= 10
        return f"K{km}+{offset:03d}"
    match = STK_ALT_RE.search(text)
    if match:
        km = int(float(match.group(1)) * 1000)
        offset = int(match.group(2) or 0)
        return f"K{(km + offset) // 1000}+{(km + offset) % 1000:03d}"
    return None


def rule_extract(db: Session, record: InspectionRecord) -> dict:
    text = record.raw_text or ""
    route_match = ROUTE_RE.search(text)
    route_code = route_match.group(1).upper() if route_match else record.route_code
    stk = _parse_stk(text) or (record.stk_raw if record.stk_raw else None)
    distress_type = _distress_type(text)
    severity, severity_explicit = _severity(text)
    quantity, dropped = clean_quantity(_parse_quantity(text))
    clause = knowledge.find_clause(db, distress_type, text)
    spec_ref = None
    suggestion = None
    if clause:
        spec_ref = {"code": clause.doc_code, "clause": clause.clause_no, "version": clause.version}
        suggestion = _suggestion(distress_type, quantity)

    matched = 0
    matched += 1 if route_match else 0
    matched += 1 if stk else 0
    matched += 1 if distress_type != "其他" else 0
    matched += 1 if severity_explicit else 0
    matched += 1 if any(value is not None for value in quantity.values()) else 0
    matched += 1 if spec_ref else 0
    matched += 1 if suggestion else 0
    confidence = round(min(0.86, 0.868 * matched / 7), 2) if matched else 0.30

    need_manual = confidence < 0.75
    reasons = []
    if confidence < 0.75:
        reasons.append("confidence_lt_0.75")
    if severity == "重":
        reasons.append("severity_heavy")
    if not spec_ref:
        reasons.append("no_clause")
    if dropped:
        reasons.append("quantity_invalid:" + ",".join(dropped))
        need_manual = True

    fields = {
        "route_code": route_code,
        "stk": stk,
        "distress_type": distress_type,
        "severity": severity,
        "quantity": quantity,
        "spec_ref": spec_ref,
        "suggestion": suggestion,
    }
    return {
        "record_id": record.record_id,
        "fields": fields if stk else {**fields, "stk": None},
        "confidence": confidence,
        "need_manual": need_manual,
        "manual_reasons": reasons,
        "clause_matched": bool(spec_ref),
        "engine": "rule",
    }


EXTRACT_PROMPT = """从巡查员口语记录中抽取公路病害字段，只输出 JSON，不要解释。
字段：route_code(X101 形式)、stk(K12+350 形式)、distress_type(裂缝类/坑槽/车辙/松散/沉陷/泛油/修补不良/其他)、
severity(轻/中/重)、quantity{length_m,width_mm,area_m2,depth_mm}、suggestion(≤80字)。
无法确定的字段填 null，不要编造。"""


def extract(db: Session, record: InspectionRecord) -> dict:
    cfg = settings.rag_llm
    if llm.available(cfg):
        response = llm.chat(
            cfg,
            [
                {"role": "system", "content": EXTRACT_PROMPT},
                {"role": "user", "content": record.raw_text},
            ],
        )
        content = ""
        if response:
            content = (response.get("choices") or [{}])[0].get("message", {}).get("content") or ""
        parsed = llm.extract_json(content)
        if isinstance(parsed, dict) and parsed:
            try:
                stk = _parse_stk(str(parsed.get("stk") or "")) if parsed.get("stk") else None
                distress_type = parsed.get("distress_type") or "其他"
                severity = parsed.get("severity") if parsed.get("severity") in {"轻", "中", "重"} else "中"
                quantity, dropped = clean_quantity(parsed.get("quantity"))
                clause = knowledge.find_clause(db, distress_type, record.raw_text)
                spec_ref = (
                    {"code": clause.doc_code, "clause": clause.clause_no, "version": clause.version}
                    if clause
                    else None
                )
                try:
                    confidence = round(float(parsed.get("confidence") or 0.8), 2)
                except (TypeError, ValueError):
                    confidence = 0.8
                confidence = max(0.0, min(1.0, confidence))
                reasons = []
                if confidence < 0.75:
                    reasons.append("confidence_lt_0.75")
                if severity == "重":
                    reasons.append("severity_heavy")
                if not spec_ref:
                    reasons.append("no_clause")
                if dropped:
                    # 模型给出越界/非数值数量：已置空，必须人工补齐后再入库
                    reasons.append("quantity_invalid:" + ",".join(dropped))
                if not stk:
                    reasons.append("stk_missing")
                return {
                    "record_id": record.record_id,
                    "fields": {
                        "route_code": parsed.get("route_code") or record.route_code,
                        "stk": stk,
                        "distress_type": distress_type,
                        "severity": severity,
                        "quantity": quantity,
                        "spec_ref": spec_ref,
                        "suggestion": parsed.get("suggestion") or (_suggestion(distress_type, quantity) if spec_ref else None),
                    },
                    "confidence": confidence,
                    "need_manual": confidence < 0.75 or bool(dropped) or not stk,
                    "manual_reasons": reasons,
                    "clause_matched": bool(spec_ref),
                    "engine": "llm",
                }
            except (TypeError, ValueError, AttributeError) as exc:
                logger.warning("LLM 抽取结果校验失败，降级规则抽取: %s", exc)
        logger.info("LLM 未返回合法 JSON，降级规则抽取 record=%s", record.record_id)
    return rule_extract(db, record)