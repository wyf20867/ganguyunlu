"""PCI 趋势与病害 Top3（检测 CSV 为 B 档样例数据，不入 10 张业务表）。"""
from __future__ import annotations

import csv
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import InspectionItem, InspectionRecord, Route, RouteElement

# 检测 CSV 是随代码分发的固件数据（backend/app/resources/），不是运行时产物：
# 路径按模块定位，与 DATA_DIR 无关，改数据目录不会让它消失。
_CSV_PATH = settings.resources_dir / "perception" / "detection_2025.csv"
_cache: dict = {"mtime": None, "rows": []}


def load_detection() -> list[dict]:
    if not _CSV_PATH.exists():
        return []
    mtime = _CSV_PATH.stat().st_mtime
    if _cache["mtime"] == mtime:
        return _cache["rows"]
    rows: list[dict] = []
    with _CSV_PATH.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            try:
                rows.append(
                    {
                        "element_id": row["element_id"],
                        "route_code": row["route_code"],
                        "detect_date": row["detect_date"],
                        "pci": float(row["pci"]),
                        "iri": float(row.get("iri") or 0),
                        "rdi": float(row.get("rdi") or 0),
                        "sri": float(row.get("sri") or 0),
                    }
                )
            except (KeyError, TypeError, ValueError):
                continue
    _cache.update({"mtime": mtime, "rows": rows})
    return rows


def pci_level(pci: float | None) -> str:
    if pci is None:
        return "unknown"
    if pci >= 90:
        return "优"
    if pci >= 80:
        return "良"
    if pci >= 70:
        return "中"
    if pci >= 60:
        return "次"
    return "差"


def trend(route_code: str | None = None, element_id: str | None = None) -> list[dict]:
    rows = load_detection()
    if element_id:
        rows = [r for r in rows if r["element_id"] == element_id]
    elif route_code:
        rows = [r for r in rows if r["route_code"] == route_code]
    buckets: dict[str, list[float]] = {}
    for row in rows:
        buckets.setdefault(row["detect_date"], []).append(row["pci"])
    points = [
        {"date": date, "pci": round(sum(values) / len(values), 1), "samples": len(values)}
        for date, values in sorted(buckets.items())
    ]
    if not points and element_id:
        # 没有检测历史时退化为单元当前 PCI 单点
        return points
    return points


def top_distress(db: Session, route_code: str | None = None, element_id: str | None = None, limit: int = 3) -> list[dict]:
    stmt = (
        select(InspectionItem.distress_type)
        .join(InspectionRecord, InspectionRecord.record_id == InspectionItem.record_id)
        .where(InspectionRecord.status == 2)
    )
    if route_code:
        stmt = stmt.where(InspectionRecord.route_code == route_code)
    if element_id:
        stmt = stmt.where(InspectionItem.element_id == element_id)
    counter = Counter(db.scalars(stmt))
    total = sum(counter.values()) or 1
    return [
        {"type": name, "count": count, "ratio": round(count / total, 3)}
        for name, count in counter.most_common(limit)
    ]


def route_overview(db: Session, route_code: str) -> dict:
    route = db.scalar(select(Route).where(Route.route_code == route_code, Route.is_deleted == 0))
    elements = list(
        db.scalars(
            select(RouteElement).where(
                RouteElement.route_code == route_code,
                RouteElement.component_type == "PAVEMENT",
                RouteElement.is_deleted == 0,
            ).order_by(RouteElement.seq)
        )
    )
    values = [float(item.pci_value) for item in elements if item.pci_value is not None]
    distribution = Counter(pci_level(value) for value in values)
    return {
        "route": route.route_name if route else route_code,
        "pavement_units": len(elements),
        "pci_avg": round(sum(values) / len(values), 1) if values else None,
        "pci_min": round(min(values), 1) if values else None,
        "pci_max": round(max(values), 1) if values else None,
        "distribution": dict(distribution),
    }
