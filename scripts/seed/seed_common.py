"""数据底座生成工具：县道、443 个模型节点、PCI 与几何。"""
from __future__ import annotations

import math
import random
from datetime import date, datetime, timedelta

ROUTES = [
    {
        "route_code": "X101",
        "route_name": "城关—磐安",
        "length_km": 90.0,
        "pavement_type": "沥青混凝土",
        "admin_unit": "甘谷县公路养护管理站",
        "start": (105.3000, 34.7800),
        "end": (105.5200, 34.8600),
        "curve": 0.012,
    },
    {
        "route_code": "X102",
        "route_name": "大像山—武家河",
        "length_km": 70.0,
        "pavement_type": "沥青混凝土",
        "admin_unit": "甘谷县公路养护管理站",
        "start": (105.3350, 34.7250),
        "end": (105.4500, 34.9000),
        "curve": -0.010,
    },
    {
        "route_code": "X103",
        "route_name": "新兴—安远",
        "length_km": 54.0,
        "pavement_type": "沥青混凝土",
        "admin_unit": "甘谷县公路养护管理站",
        "start": (105.3800, 34.8000),
        "end": (105.5500, 34.7200),
        "curve": 0.008,
    },
]

PAVEMENT_UNITS = {"X101": 180, "X102": 140, "X103": 108}
DISTRESS_TYPES = ["裂缝类", "坑槽", "车辙", "松散", "沉陷", "泛油", "修补不良"]
DETECT_DATES = ["2025-12-15", "2026-02-15", "2026-04-15", "2026-06-15", "2026-08-15"]


def stk(meters: int | float) -> str:
    value = int(meters)
    return f"K{value // 1000}+{value % 1000:03d}"


def route_point(route: dict, meters: float) -> tuple[float, float]:
    """沿路线插值（lon, lat），用正弦扰动模拟弯曲。"""
    total = route["length_km"] * 1000
    ratio = max(0.0, min(1.0, meters / total))
    lon = route["start"][0] + (route["end"][0] - route["start"][0]) * ratio
    lat = route["start"][1] + (route["end"][1] - route["start"][1]) * ratio
    lon += route["curve"] * math.sin(ratio * math.pi * 3)
    lat += route["curve"] * 0.6 * math.sin(ratio * math.pi * 2)
    return round(lon, 6), round(lat, 6)


def build_elements() -> list[dict]:
    """428 路面单元 + 6 桥 + 6 涵 + 3 边坡 = 443。"""
    elements: list[dict] = []
    bridge_plan = {"X101": 3, "X102": 2, "X103": 1}
    culvert_plan = {"X101": 3, "X102": 2, "X103": 1}
    slope_plan = {"X101": 1, "X102": 1, "X103": 1}

    for route in ROUTES:
        code = route["route_code"]
        units = PAVEMENT_UNITS[code]
        for seq in range(1, units + 1):
            start = (seq - 1) * 500
            end = seq * 500
            pci = round(pci_latest(code, seq), 1)
            elements.append(
                {
                    "element_id": f"{code}-{stk(start)}-{stk(end)}-PV-{seq:03d}",
                    "route_code": code,
                    "start_stk": stk(start),
                    "end_stk": stk(end),
                    "component_type": "PAVEMENT",
                    "seq": seq,
                    "lrs_start": float(start),
                    "lrs_end": float(end),
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [list(route_point(route, start)), list(route_point(route, end))],
                    },
                    "pci_value": pci,
                }
            )

        total = route["length_km"] * 1000
        for kind, count, span in (("BR", bridge_plan[code], 60), ("CU", culvert_plan[code], 30), ("SL", slope_plan[code], 80)):
            for index in range(1, count + 1):
                start = int(total / (count + 1) * index / 500) * 500
                end = min(start + span, int(total))
                pci = round(pci_latest(code, 300 + index + (start // 500)), 1)
                elements.append(
                    {
                        "element_id": f"{code}-{stk(start)}-{stk(end)}-{kind}-{index:03d}",
                        "route_code": code,
                        "start_stk": stk(start),
                        "end_stk": stk(end),
                        "component_type": {"BR": "BRIDGE", "CU": "CULVERT", "SL": "SLOPE"}[kind],
                        "seq": index,
                        "lrs_start": float(start),
                        "lrs_end": float(end),
                        "geometry": {
                            "type": "LineString",
                            "coordinates": [list(route_point(route, start)), list(route_point(route, end))],
                        },
                        "pci_value": pci,
                    }
                )
    return elements


def pci_latest(route_code: str, seq: int) -> float:
    rng = random.Random(f"pci-{route_code}-{seq}")
    base = 79.0 + 9.5 * math.sin(seq / 21.0) + 5.0 * math.cos(seq / 8.0) + rng.uniform(-4.0, 4.0)
    return max(52.0, min(97.0, base))


def pci_history(route_code: str, seq: int) -> list[dict]:
    latest = pci_latest(route_code, seq)
    rng = random.Random(f"hist-{route_code}-{seq}")
    values = []
    for index, detect_date in enumerate(DETECT_DATES):
        # 时间越早，PCI 略高（模拟衰减），叠加检测噪声
        decay = (len(DETECT_DATES) - 1 - index) * 0.9
        value = latest + decay + rng.uniform(-1.2, 1.2)
        values.append({"detect_date": detect_date, "pci": round(max(45.0, min(99.0, value)), 1)})
    values[-1]["pci"] = round(latest, 1)
    return values


def element_for_stk(elements: list[dict], route_code: str, meters: int) -> dict | None:
    candidates = [
        item
        for item in elements
        if item["route_code"] == route_code and item["component_type"] == "PAVEMENT"
        and item["lrs_start"] <= meters < item["lrs_end"]
    ]
    if candidates:
        return candidates[0]
    pavement = [item for item in elements if item["route_code"] == route_code and item["component_type"] == "PAVEMENT"]
    return pavement[-1] if pavement else None


KNOWLEDGE_DOCS = [
    {
        "doc_code": "JTG 5210-2018",
        "clause_no": "4.1.1",
        "title": "公路技术状况评定标准 · PCI 等级划分",
        "content": "路面损坏状况指数 PCI 按优、良、中、次、差五级评定：PCI≥90 为优，80≤PCI<90 为良，70≤PCI<80 为中，60≤PCI<70 为次，PCI<60 为差。检测评定应覆盖全部路面单元，PCI 低于 70 的单元应纳入年度养护计划。",
        "distress_types": "裂缝类,坑槽,车辙,松散,沉陷,泛油,修补不良,其他",
        "effective_date": "2019-05-01",
        "version": "2018",
    },
    {
        "doc_code": "JTG 5210-2018",
        "clause_no": "4.2.1",
        "title": "路面损坏类型分类",
        "content": "沥青路面损坏分为裂缝类（龟裂、块状裂缝、纵向裂缝、横向裂缝）、变形类（车辙、沉陷）、松散类（坑槽、松散）、其他类（泛油、修补不良）。现场记录应逐处登记桩号、损坏类型、严重程度与数量。",
        "distress_types": "裂缝类,坑槽,车辙,松散,沉陷,泛油,修补不良",
        "effective_date": "2019-05-01",
        "version": "2018",
    },
    {
        "doc_code": "JTG 5210-2018",
        "clause_no": "5.1.1",
        "title": "检测与评定频率",
        "content": "路面损坏状况检测每年不应少于 1 次，PCI 低于 70 或病害发展较快路段应增加检测频次。检测数据应与路段单元编码、桩号线性参照系统保持一致。",
        "distress_types": "其他",
        "effective_date": "2019-05-01",
        "version": "2018",
    },
    {
        "doc_code": "JTG 5142-2019",
        "clause_no": "5.1.1",
        "title": "沥青路面裂缝处治",
        "content": "裂缝宽度小于 3mm 的，宜采用灌缝处理，灌缝后观测 30 天；裂缝宽度大于等于 3mm 的，宜开槽灌缝或贴缝带处理。雨季前应完成裂缝封水，防止雨水下渗造成基层损坏。",
        "distress_types": "裂缝类",
        "effective_date": "2019-12-01",
        "version": "2019",
    },
    {
        "doc_code": "JTG 5142-2019",
        "clause_no": "5.1.2",
        "title": "坑槽修补",
        "content": "坑槽深度小于 30mm 的，宜采用冷补料临时修复，48 小时内完成；深度大于等于 30mm 的，应切割成规则形状、清理基层后热拌沥青混合料分层压实，7 日内完成。修补面积应大于病害面积并形成规则边缘。",
        "distress_types": "坑槽",
        "effective_date": "2019-12-01",
        "version": "2019",
    },
    {
        "doc_code": "JTG 5142-2019",
        "clause_no": "5.2.1",
        "title": "车辙处治",
        "content": "车辙深度大于等于 15mm 或影响行车安全的路段，宜铣刨上面层后重新罩面；车辙深度小于 15mm 的，可暂观测并纳入下一年度罩面计划。",
        "distress_types": "车辙",
        "effective_date": "2019-12-01",
        "version": "2019",
    },
    {
        "doc_code": "JTG 5142-2019",
        "clause_no": "5.2.2",
        "title": "松散与露骨处治",
        "content": "路面松散、露骨路段，宜先清扫干净，喷洒沥青再生剂并撒布集料，压实成型；松散面积较大或基层外露的，应进行封层或稀浆封层处理。",
        "distress_types": "松散",
        "effective_date": "2019-12-01",
        "version": "2019",
    },
    {
        "doc_code": "JTG 5142-2019",
        "clause_no": "5.3.1",
        "title": "泛油处治",
        "content": "路面泛油路段宜撒布石屑或机制砂吸附多余沥青，碾压后清扫；泛油严重且伴随车辙的，应铣刨后重新铺筑面层。处理完成后应持续观测 30 天。",
        "distress_types": "泛油",
        "effective_date": "2019-12-01",
        "version": "2019",
    },
    {
        "doc_code": "JTG 5142-2019",
        "clause_no": "5.4.1",
        "title": "修补不良处治",
        "content": "既有修补层出现脱落、松散、边缘开裂的，应凿除原修补层至稳定基层，清扫后重新铺筑，并检查基层是否存在软弱夹层；新旧结合面应涂刷粘层油。",
        "distress_types": "修补不良",
        "effective_date": "2019-12-01",
        "version": "2019",
    },
    {
        "doc_code": "JTG 5150-2020",
        "clause_no": "6.1.1",
        "title": "路基沉陷处治",
        "content": "路基沉陷应查明原因，浅层沉陷宜开挖换填并分层压实，深层沉陷应进行注浆或桩基处理；处治后应完善排水，设置观测点观测不少于 30 天。",
        "distress_types": "沉陷",
        "effective_date": "2020-10-01",
        "version": "2020",
    },
    {
        "doc_code": "JTG 5150-2020",
        "clause_no": "6.2.1",
        "title": "路基排水",
        "content": "路基排水设施应保持畅通，边沟、排水沟淤积应及时清淤；雨季前应检查排水设施完整性，发现冲刷、堵塞应在 7 日内修复。",
        "distress_types": "沉陷,其他",
        "effective_date": "2020-10-01",
        "version": "2020",
    },
    {
        "doc_code": "JTG 5120-2021",
        "clause_no": "7.1.1",
        "title": "桥面铺装养护",
        "content": "桥面铺装出现裂缝、坑槽时，应及时封水修补，修补材料应与原桥面铺装相容；桥面破损面积超过 10% 的，应进行桥面铺装整体翻修。",
        "distress_types": "裂缝类,坑槽",
        "effective_date": "2021-09-01",
        "version": "2021",
    },
    {
        "doc_code": "JTG 5120-2021",
        "clause_no": "7.2.1",
        "title": "伸缩缝养护",
        "content": "伸缩缝应每季度检查一次，清除杂物，发现锚固区混凝土开裂、止水带损坏应在 15 日内修复，确保伸缩功能正常。",
        "distress_types": "其他",
        "effective_date": "2021-09-01",
        "version": "2021",
    },
    {
        "doc_code": "JTG 5120-2021",
        "clause_no": "7.3.1",
        "title": "支座养护",
        "content": "支座应保持清洁、无偏压，发现脱空、剪切变形超限应及时更换；更换支座应同步顶升，顶升方案须经技术负责人审批。",
        "distress_types": "其他",
        "effective_date": "2021-09-01",
        "version": "2021",
    },
    {
        "doc_code": "JTG 5142-2019",
        "clause_no": "6.1.1",
        "title": "养护作业安全",
        "content": "沥青路面养护作业应设置作业控制区，摆放警示标志，作业人员穿戴反光服；夜间或恶劣天气不得进行热拌沥青摊铺作业。",
        "distress_types": "其他",
        "effective_date": "2019-12-01",
        "version": "2019",
    },
    {
        "doc_code": "JTG 5210-2018",
        "clause_no": "4.3.1",
        "title": "病害记录要求",
        "content": "病害记录应包含路线编码、桩号、损坏类型、严重程度、数量与现场照片；巡查记录应在当日完成上报，不得跨日合并填报。",
        "distress_types": "其他",
        "effective_date": "2019-05-01",
        "version": "2018",
    },
    {
        "doc_code": "JTG 5142-2019",
        "clause_no": "4.1.1",
        "title": "养护方案编制",
        "content": "养护方案应依据检测评定结果、病害类型与严重程度编制，明确处治工艺、材料、工期与验收要求；方案应经技术负责人审核后实施。",
        "distress_types": "其他",
        "effective_date": "2019-12-01",
        "version": "2019",
    },
    {
        "doc_code": "JTG 5142-2019",
        "clause_no": "4.2.1",
        "title": "病害分级处置",
        "content": "轻微病害以观测和预防性养护为主；中等病害应纳入月度养护计划并及时处治；严重病害应立即设置警示、限制通行并启动应急处置。",
        "distress_types": "其他",
        "effective_date": "2019-12-01",
        "version": "2019",
    },
    {
        "doc_code": "JTG 5150-2020",
        "clause_no": "5.1.1",
        "title": "边坡巡查",
        "content": "边坡应重点检查坡面冲刷、裂缝、崩塌与排水设施，汛期前后各检查一次；发现坡面裂缝应设置观测点并限制坡顶堆载。",
        "distress_types": "其他",
        "effective_date": "2020-10-01",
        "version": "2020",
    },
    {
        "doc_code": "JTG 5120-2021",
        "clause_no": "8.1.1",
        "title": "涵洞养护",
        "content": "涵洞应每年汛前检查一次，清除进出口淤积物，修复破损翼墙与八字墙；发现涵身裂缝应评估结构安全并及时修补。",
        "distress_types": "其他",
        "effective_date": "2021-09-01",
        "version": "2021",
    },
]
