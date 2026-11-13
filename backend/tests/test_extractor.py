"""口语化抽取与响应构建的健壮性测试（历史 500 的直接防线）。"""
from __future__ import annotations

import json


def test_extract_cleans_out_of_range_quantity(monkeypatch):
    """模型返回越界/非数值数量时应置空并标记人工，不能抛异常。"""
    from types import SimpleNamespace

    from app.core.db import SessionLocal
    from app.schemas import ExtractData
    from app.services import extractor, llm

    record = SimpleNamespace(
        record_id="XJ-TEST-EXTRACT",
        raw_text="X101线K12+350处发现一条横向裂缝，宽约7500毫米，长6.5米",
        route_code="X101",
        stk_raw=None,
    )

    def fake_chat(*_args, **_kwargs):
        payload = {
            "route_code": "X101",
            "stk": "K12+350",
            "distress_type": "裂缝类",
            "severity": "中",
            "quantity": {"length_m": 6.5, "width_mm": 7500, "area_m2": None, "depth_mm": None},
            "suggestion": "灌缝处理",
            "confidence": 0.9,
        }
        return {"choices": [{"message": {"content": json.dumps(payload, ensure_ascii=False)}}]}

    monkeypatch.setattr(llm, "available", lambda _cfg: True)
    monkeypatch.setattr(llm, "chat", fake_chat)

    with SessionLocal() as db:
        result = extractor.extract(db, record)

    assert result["fields"]["quantity"]["width_mm"] is None
    assert result["need_manual"] is True
    assert any(reason.startswith("quantity_invalid") for reason in result["manual_reasons"])
    # 响应模型必须能通过校验（否则接口会 500）
    ExtractData(
        record_id=record.record_id,
        fields=result["fields"],
        confidence=result["confidence"],
        need_manual=result["need_manual"],
        manual_reasons=result["manual_reasons"],
    )


def test_build_extract_data_falls_back_on_validation_error():
    """即使上游给出非法字段，响应构建也必须降级而不是抛异常（历史 500 的直接防线）。"""
    from types import SimpleNamespace

    from app.api.inspections import _build_extract_data
    from app.core.db import SessionLocal

    record = SimpleNamespace(
        record_id="XJ-TEST-FALLBACK",
        raw_text="X101线K12+350处裂缝，宽约3毫米，长约6米",
        route_code="X101",
        stk_raw="K12+350",
    )
    bad_result = {
        "record_id": record.record_id,
        "fields": {
            "route_code": "X101",
            "stk": "K12+350",
            "distress_type": "裂缝类",
            "severity": "中",
            "quantity": {"length_m": 6.0, "width_mm": 7500, "area_m2": None, "depth_mm": None},
            "spec_ref": None,
            "suggestion": "灌缝",
        },
        "confidence": 0.9,
        "need_manual": False,
        "manual_reasons": [],
        "clause_matched": False,
        "engine": "llm",
    }
    with SessionLocal() as db:
        data = _build_extract_data(db, record, bad_result)

    assert data["need_manual"] is True
    assert "schema_validation_failed" in data["manual_reasons"]
    assert data["engine"] == "rule"
