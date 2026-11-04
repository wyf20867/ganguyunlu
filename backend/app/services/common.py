"""通用业务工具：桩号、分页、编号、时间格式化。"""
from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import BizError

STK_PATTERN = re.compile(r"K?\s*(\d+)\s*[+＋]\s*(\d{1,3})", re.IGNORECASE)
STK_ALT_PATTERN = re.compile(r"(\d+(?:\.\d+)?)\s*公里\s*\D{0,3}(\d{1,3})?\s*米?")


def stk_to_m(stk: str | None) -> int | None:
    """K12+350 / 12+350 / K12+35 -> 12350 米。"""
    if not stk:
        return None
    text = str(stk).strip().replace(" ", "")
    match = STK_PATTERN.search(text)
    if match:
        km, offset = int(match.group(1)), int(match.group(2))
        if len(match.group(2)) == 1:
            offset *= 100
        elif len(match.group(2)) == 2:
            offset *= 10
        return km * 1000 + offset
    match = STK_ALT_PATTERN.search(text)
    if match:
        km = float(match.group(1))
        offset = int(match.group(2) or 0)
        return int(km * 1000) + offset
    return None


def m_to_stk(meters: int | float | None) -> str:
    if meters is None:
        return ""
    value = int(round(float(meters)))
    return f"K{value // 1000}+{value % 1000:03d}"


def parse_datetime(value: str | datetime | None, default: datetime | None = None) -> datetime:
    if isinstance(value, datetime):
        return value
    if value:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
            try:
                return datetime.strptime(str(value)[:19], fmt)
            except ValueError:
                continue
    return default or datetime.now()


def fmt_dt(value: datetime | None) -> str | None:
    return value.strftime("%Y-%m-%d %H:%M:%S") if value else None


def month_range(month: str) -> tuple[datetime, datetime]:
    """YYYY-MM -> [月初, 下月初)；非法月份抛业务错误，避免 ValueError 变成 500。"""
    try:
        year_s, mon_s = str(month).split("-")
        year, mon = int(year_s), int(mon_s)
    except (AttributeError, TypeError, ValueError) as exc:
        raise BizError(4000, f"月份格式非法：{month}，应为 YYYY-MM", 400) from exc
    if not 1 <= mon <= 12 or not 2000 <= year <= 2100:
        raise BizError(4000, f"月份超出范围：{month}，应为 2000-01 ~ 2100-12", 400)
    start = datetime(year, mon, 1)
    end = datetime(year + (mon == 12), 1 if mon == 12 else mon + 1, 1)
    return start, end


def today() -> date:
    return datetime.now().date()


def page_payload(items: list[Any], total: int, page: int, page_size: int) -> dict:
    return {"total": total, "page": page, "page_size": page_size, "list": items}


def paginate(db: Session, stmt, page: int, page_size: int) -> tuple[list, int]:
    total = int(db.scalar(select(func.count()).select_from(stmt.subquery())) or 0)
    rows = list(db.scalars(stmt.offset((page - 1) * page_size).limit(page_size)))
    return rows, total


def next_seq(db: Session, model, field: str, prefix: str) -> int:
    """按前缀取当天最大序号（用于业务编号）。"""
    like = f"{prefix}%"
    last = db.scalar(
        select(getattr(model, field)).where(getattr(model, field).like(like)).order_by(
            getattr(model, field).desc()
        ).limit(1)
    )
    if not last:
        return 1
    tail = re.sub(r"\D", "", str(last)[-3:])
    try:
        return int(tail) + 1
    except ValueError:
        return 1


def geom_center(geometry: dict | None) -> list[float] | None:
    if not geometry:
        return None
    coords = geometry.get("coordinates") or []
    if not coords:
        return None
    lat_sum = sum(point[1] for point in coords) / len(coords)
    lon_sum = sum(point[0] for point in coords) / len(coords)
    return [round(lon_sum, 6), round(lat_sum, 6)]


def truncate(value: Any, limit: int = 500) -> Any:
    text = value if isinstance(value, str) else str(value)
    return text if len(text) <= limit else text[:limit] + "...(truncated)"
