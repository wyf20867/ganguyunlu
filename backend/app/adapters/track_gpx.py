"""GPX 轨迹解析与定位偏差计算（B 档固定签名，样例轨迹为模拟数据）。"""
from __future__ import annotations

import math
import xml.etree.ElementTree as ET
from pathlib import Path


def parse_gpx(path: str | Path) -> list[dict]:
    file_path = Path(path)
    if not file_path.exists():
        return []
    try:
        root = ET.parse(file_path).getroot()
    except ET.ParseError:
        return []
    points = []
    for tag in (".//{*}trkpt", ".//{*}rtept", ".//{*}wpt"):
        for node in root.findall(tag):
            lat, lon = node.get("lat"), node.get("lon")
            if lat and lon:
                points.append({"lat": float(lat), "lon": float(lon)})
        if points:
            break
    return points


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def nearest_offset(points: list[dict], lat: float, lon: float) -> float:
    if not points:
        return 0.0
    return round(min(haversine_m(lat, lon, p["lat"], p["lon"]) for p in points), 1)
