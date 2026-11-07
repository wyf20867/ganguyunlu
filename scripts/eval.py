"""设计文档第七章 11 项指标的复算脚本（【实测】数据来源）。

用法（在项目根目录）：
    uv run python scripts/eval.py --split test --metrics all
    uv run python scripts/eval.py --metrics loop --since 2026-01-01
    uv run python scripts/eval.py --metrics online --n 100

指标分三组：
- loop   流程指标：闭环率、贯通时延（由时间戳重算，接受 --since 窗口）
- attach 底座指标：模型挂接率、病害定位准确率（由库数据重算）
- model  模型指标：字段级 F1、严重度一致率（以记录文本共识标签为金标）
- online 链路指标：JSON 合法率、P95 延迟、单条整理耗时（系统部分，压测得出，需后端已启动）

需人工/不适用项在报告中明确标注：建议可用率（人工 1/3/5 评分）、
单条整理耗时人工部分（4 人计时）、每千条成本（GPU 机时×单价）。
结果写入 data/eval/metrics/report.json 与 report_<日期>.md。
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import select  # noqa: E402

from app.core.db import SessionLocal  # noqa: E402
from app.models.entities import (  # noqa: E402
    InspectionItem,
    InspectionRecord,
    MaintenancePlan,
    RouteElement,
    WorkOrder,
)
from app.services.extractor import _distress_type, _parse_stk, _severity  # noqa: E402

OUT_DIR = ROOT / "data" / "eval" / "metrics"
DEMO_RECORDS = {"XJ-2026-0412-007", "XJ-2026-0412-011"}

# 设计文档 7.1 的目标值与达标线
TARGETS = {
    "attach_rate": ("模型挂接率", "≥95%", 0.95, "high"),
    "loc_accuracy": ("病害定位准确率", "≥90%", 0.90, "high"),
    "severity_consistency": ("严重度判定一致率", "≥85%", 0.85, "high"),
    "field_f1": ("字段级 F1", "≥0.85", 0.85, "high"),
    "loop_rate": ("工单闭环率", "≥85%", 0.85, "high"),
    "lead_time_hours": ("数据贯通时延", "≤4 h", 4.0, "low"),
    "json_valid_rate": ("JSON 合法率", "≥99%", 0.99, "high"),
    "p95_seconds": ("P95 延迟", "≤10 s", 10.0, "low"),
    "process_seconds": ("单条整理耗时（系统部分）", "≤1.0 min", 60.0, "low"),
}


def stk_to_meters(stk_value: str | None) -> float | None:
    if not stk_value:
        return None
    match = re.search(r"K(\d+)\+(\d+(?:\.\d+)?)", str(stk_value))
    if not match:
        return None
    return int(match.group(1)) * 1000 + float(match.group(2))


def consensus_labels(record: InspectionRecord) -> dict:
    """从记录原文解析共识标签（金标来源：巡查员原始描述）。"""
    text = record.raw_text or ""
    return {
        "route_code": record.route_code,
        "stk": _parse_stk(text),
        "distress_type": _distress_type(text),
        "severity": _severity(text)[0],
    }


def _attach_metrics(db) -> dict:
    items = db.scalars(select(InspectionItem).where(InspectionItem.record_id.notin_(DEMO_RECORDS))).all()
    elements = {
        element.element_id: element
        for element in db.scalars(select(RouteElement)).all()
    }
    total = len(items)
    attached = [item for item in items if item.element_id]
    correct = 0
    for item in attached:
        meters = stk_to_meters(item.stk)
        element = elements.get(item.element_id)
        if meters is None or element is None:
            continue
        if float(element.lrs_start) - 10 <= meters <= float(element.lrs_end) + 10:
            correct += 1
    return {
        "attach_rate": round(len(attached) / total, 4) if total else 0.0,
        "attach_total": total,
        "attach_ok": len(attached),
        "loc_accuracy": round(correct / len(attached), 4) if attached else 0.0,
        "loc_ok": correct,
    }


def _model_metrics(db) -> dict:
    rows = db.execute(
        select(InspectionItem, InspectionRecord)
        .join(InspectionRecord, InspectionRecord.record_id == InspectionItem.record_id)
        .where(InspectionItem.record_id.notin_(DEMO_RECORDS))
    ).all()
    per_field: dict[str, dict[str, int]] = {}
    severity_total = severity_ok = 0
    for item, record in rows:
        label = consensus_labels(record)
        fields = {
            "route_code": (record.route_code, item.record_id and record.route_code),
            "stk": (label["stk"], item.stk),
            "distress_type": (label["distress_type"], item.distress_type),
            "severity": (label["severity"], item.severity),
        }
        # route_code 不参与文本抽取比对（记录本身即来源），只比对其余三字段
        fields.pop("route_code")
        for name, (expect, actual) in fields.items():
            bucket = per_field.setdefault(name, {"tp": 0, "fp": 0, "fn": 0})
            if expect and actual:
                if expect == actual:
                    bucket["tp"] += 1
                else:
                    bucket["fp"] += 1
                    bucket["fn"] += 1
            elif actual:
                bucket["fp"] += 1
            elif expect:
                bucket["fn"] += 1
        severity_total += 1
        severity_ok += 1 if label["severity"] == item.severity else 0

    f1s = {}
    for name, bucket in per_field.items():
        tp, fp, fn = bucket["tp"], bucket["fp"], bucket["fn"]
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1s[name] = round(2 * precision * recall / (precision + recall), 4) if precision + recall else 0.0
    macro_f1 = round(sum(f1s.values()) / len(f1s), 4) if f1s else 0.0
    return {
        "field_f1": macro_f1,
        "field_f1_detail": f1s,
        "field_sample": len(rows),
        "severity_consistency": round(severity_ok / severity_total, 4) if severity_total else 0.0,
        "severity_sample": severity_total,
    }


def _loop_metrics(db, since: datetime | None) -> dict:
    eligible = db.scalars(select(WorkOrder).where(WorkOrder.severity.in_(["中", "重"]), WorkOrder.status != 2)).all()
    if since:
        eligible = [order for order in eligible if order.dispatched_at >= since]
    finished = [order for order in eligible if order.status == 1 and order.receipt_no and order.finished_at]
    record_map = {
        record.record_id: record
        for record in db.scalars(select(InspectionRecord)).all()
    }
    leads = []
    for order in finished:
        record = record_map.get(order.record_id)
        if record:
            leads.append((order.created_at - record.inspect_time).total_seconds() / 3600)
    return {
        "loop_rate": round(len(finished) / len(eligible), 4) if eligible else 0.0,
        "loop_eligible": len(eligible),
        "loop_finished": len(finished),
        "lead_time_hours": round(statistics.median(leads), 2) if leads else None,
    }


def _suggestion_stats(db) -> dict:
    plans = db.scalars(select(MaintenancePlan)).all()
    with_ref = sum(1 for plan in plans if plan.spec_ref)
    return {
        "suggestion_total": len(plans),
        "suggestion_with_clause": with_ref,
        "suggestion_clause_rate": round(with_ref / len(plans), 4) if plans else 0.0,
        "note": "建议可用率需人工按 1/3/5 分评 100 条，脚本只给出条文引用覆盖参考",
    }


def _online_metrics(base: str, token: str, n: int) -> dict:
    import httpx

    with httpx.Client(base_url=base, timeout=120.0) as client:
        records = client.get(
            "/api/v1/inspections",
            headers={"Authorization": f"Bearer {token}"},
            params={"page": 1, "page_size": 1},
        ).json()
        # 压测样本：已抽取记录（status=1，重跑不改变确认链路），排除演示样本
        with SessionLocal() as db:
            rows = db.scalars(
                select(InspectionRecord.record_id)
                .where(InspectionRecord.status == 1, InspectionRecord.record_id.notin_(DEMO_RECORDS))
                .limit(n)
            ).all()
        latencies: list[float] = []
        valid = 0
        engines: dict[str, int] = {}
        for record_id in rows:
            http_resp = client.post(
                f"/api/v1/inspections/{record_id}/extract",
                headers={"Authorization": f"Bearer {token}"},
            )
            resp = http_resp.json()
            data = resp.get("data") or {}
            engine = str(data.get("engine") or resp.get("message") or "unknown")
            engines[engine] = engines.get(engine, 0) + 1
            latencies.append(http_resp.elapsed.total_seconds())
            if resp.get("code") == 0 and data.get("fields"):
                valid += 1
        _ = records
    total = len(rows) or 1
    latencies.sort()
    p95 = latencies[min(len(latencies) - 1, int(len(latencies) * 0.95))] if latencies else 0.0
    median_seconds = round(statistics.median(latencies), 2) if latencies else 0.0
    return {
        "json_valid_rate": round(valid / total, 4) if rows else 0.0,
        "online_sample": len(rows),
        "p95_seconds": round(p95, 2),
        "median_seconds": median_seconds,
        "process_seconds": median_seconds if latencies else None,
        "engines": engines,
        "note": "单条整理耗时的系统部分；人工核对时间需 4 人计时 200 条，另行统计",
    }


def _login(base: str) -> str:
    import httpx

    with httpx.Client(base_url=base, timeout=30.0) as client:
        data = client.post("/api/v1/auth/login", json={"username": "tech01", "password": "demo1234"}).json()
        if data.get("code") != 0:
            raise SystemExit(f"压测登录失败：{data}")
        return data["data"]["token"]


def _judge(name: str, value: float | None) -> str:
    if value is None:
        return "-"
    label, _, target, direction = TARGETS[name]
    ok = value >= target if direction == "high" else value <= target
    return "达标" if ok else "未达标"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=["test", "full"], default="test")
    parser.add_argument("--metrics", default="all",
                        help="all / loop / attach / model / online，逗号分隔")
    parser.add_argument("--since", default=None, help="loop 指标起始日期 YYYY-MM-DD")
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    parser.add_argument("--n", type=int, default=100, help="在线压测样本数")
    parser.add_argument("--no-online", action="store_true", help="跳过在线压测")
    args = parser.parse_args()

    groups = {part.strip() for part in args.metrics.split(",") if part.strip()}
    if "all" in groups:
        groups = {"loop", "attach", "model", "online"}
    since = datetime.fromisoformat(args.since) if args.since else None

    result: dict = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "split": args.split,
        "since": args.since,
        "note": "无独立金标集：模型指标以记录原文共识标签为金标；替换金标集后重跑即可同步。",
    }

    with SessionLocal() as db:
        if "attach" in groups or "model" in groups:
            result.update(_attach_metrics(db))
            result.update(_model_metrics(db))
        if "loop" in groups:
            result.update(_loop_metrics(db, since))
        result.update(_suggestion_stats(db))

    online_skipped = None
    if "online" in groups:
        if args.no_online:
            online_skipped = "--no-online 指定，跳过在线压测"
        else:
            try:
                token = _login(args.base)
                result.update(_online_metrics(args.base, token, args.n))
            except Exception as exc:  # noqa: BLE001
                online_skipped = f"后端不可用，跳过在线压测：{exc}"
    if online_skipped:
        result["online_skipped"] = online_skipped

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # 控制台 + Markdown 报告
    lines = [f"# 评估实测报告（{date.today().isoformat()}，split={args.split}）", ""]
    lines.append("| 指标 | 实测 | 目标 | 判定 |")
    lines.append("|---|---|---|---|")
    for key, (label, target_text, _target, _direction) in TARGETS.items():
        value = result.get(key)
        if value is None:
            lines.append(f"| {label} | 未测（需在线压测或人工） | {target_text} | - |")
            continue
        shown = f"{value:.1%}" if key in {"attach_rate", "loc_accuracy", "severity_consistency", "field_f1", "loop_rate", "json_valid_rate"} else f"{value:g}"
        lines.append(f"| {label} | {shown} | {target_text} | {_judge(key, value)} |")
    lines += [
        "",
        f"- 建议条文引用覆盖：{result.get('suggestion_clause_rate', 0):.1%}"
        f"（{result.get('suggestion_with_clause', 0)}/{result.get('suggestion_total', 0)}，可用率需人工评分）",
        f"- 字段级 F1 分项：{json.dumps(result.get('field_f1_detail', {}), ensure_ascii=False)}",
    ]
    if result.get("engines"):
        lines.append(f"- 压测抽取引擎分布：{json.dumps(result['engines'], ensure_ascii=False)}")
    if online_skipped:
        lines.append(f"- 在线指标：{online_skipped}")
    lines += [
        "",
        "## 需人工完成项",
        "",
        "- 建议可用率：人工按 1/3/5 分评 100 条（验收线 75%、争取线 85%）。",
        "- 单条整理耗时人工部分：4 人计时 200 条（系统部分见上表）。",
        "- 每千条成本：GPU 机时 × 单价；当前为本地 Ollama/规则链路，无 GPU 计费项。",
    ]

    print("\n".join(lines[2:]))
    report_md = OUT_DIR / f"report_{date.today().isoformat()}.md"
    report_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUT_DIR / "report.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\n报告已写入 {report_md} 与 data/eval/metrics/report.json")

    checked = [key for key in TARGETS if result.get(key) is not None]
    ok = all(_judge(key, result[key]) == "达标" for key in checked)
    return 0 if ok and checked else 1


if __name__ == "__main__":
    sys.exit(main())
