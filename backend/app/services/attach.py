"""桩号线性参照与路段单元挂接。

三级策略：区间匹配（stk_interval）→ 轨迹校正（track_corrected）→ 人工兜底（manual_est）。
挂接失败不阻塞入库，记录进入待挂接队列。
"""
from __future__ import annotations

import logging
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.parsers.track_gpx import nearest_offset, parse_gpx
from app.core.config import settings
from app.models.entities import RouteElement
from app.services.common import m_to_stk, stk_to_m

logger = logging.getLogger("attach")


def _element_for_stk(db: Session, route_code: str, meters: int | None) -> RouteElement | None:
    if meters is None:
        return None
    return db.scalar(
        select(RouteElement).where(
            RouteElement.route_code == route_code,
            RouteElement.component_type == "PAVEMENT",
            RouteElement.lrs_start <= meters,
            RouteElement.lrs_end > meters,
            RouteElement.is_deleted == 0,
        )
    )


def _point_on_element(element: RouteElement, meters: int) -> tuple[float, float] | None:
    geometry = element.geometry or {}
    coords = geometry.get("coordinates") or []
    if not coords:
        return None
    start, end = float(element.lrs_start), float(element.lrs_end)
    span = max(end - start, 1.0)
    ratio = min(max((meters - start) / span, 0.0), 1.0)
    if len(coords) == 1:
        return coords[0][1], coords[0][0]
    segment = ratio * (len(coords) - 1)
    index = min(int(segment), len(coords) - 2)
    local = segment - index
    lon = coords[index][0] + (coords[index + 1][0] - coords[index][0]) * local
    lat = coords[index][1] + (coords[index + 1][1] - coords[index][1]) * local
    return lat, lon


def attach(db: Session, route_code: str, stk: str | None, track_file: str | None) -> dict:
    meters = stk_to_m(stk)
    element = _element_for_stk(db, route_code, meters)
    offset = 0.0
    track_points: list[dict] = []
    if track_file:
        # 兼容两处：新上传的轨迹在 perception/uploads/（运行时），
        # 历史演示轨迹是随代码分发的固件数据，在 backend/app/resources/perception/。
        safe = Path(track_file).name
        if not safe.lower().endswith(".gpx"):
            safe = ""
        path = None
        if safe:
            uploads = settings.data_dir / "perception" / "uploads" / safe
            legacy = settings.resources_dir / "perception" / safe
            path = uploads if uploads.is_file() else (legacy if legacy.is_file() else None)
        if path:
            track_points = parse_gpx(path)
        else:
            logger.warning("轨迹文件不存在，跳过轨迹校正: %s", track_file)

    method = "manual_est"
    confidence = 0.0
    if element and track_points:
        anchor = _point_on_element(element, meters or int(element.lrs_start))
        if anchor:
            offset = nearest_offset(track_points, *anchor)
        method = "track_corrected"
        confidence = 0.91 if offset <= 30 else 0.78
    elif element:
        method = "stk_interval"
        confidence = 0.94 if (meters or 0) >= int(element.lrs_start) + 10 else 0.90
    elif track_points:
        method = "manual_est"
        confidence = 0.58
    else:
        method = "manual_est"
        confidence = 0.0

    result = {
        "element_id": element.element_id if element else None,
        "attach_method": method,
        "attach_confidence": round(confidence, 2),
        "offset_m": offset,
        "route_code": route_code,
        "stk": m_to_stk(meters) if meters is not None else None,
        "component_type": element.component_type if element else None,
        "geometry": element.geometry if element else None,
        "queue": "attached" if element else "pending_attach",
    }
    logger.info("挂接 route=%s stk=%s -> %s (%s)", route_code, stk, result["element_id"], method)
    return result
