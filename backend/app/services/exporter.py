"""月报 DOCX 导出：所有数字来自 SQL 与工具函数，不手工填报。"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import cast

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.entities import InspectionRecord, MaintenancePlan, Route, WorkOrder
from app.services import pci, workorder
from app.services.common import month_range


def build_monthly_report(db: Session, month: str, operator_name: str) -> dict:
    start, end = month_range(month)
    record_total = int(
        db.scalar(
            select(func.count())
            .select_from(InspectionRecord)
            .where(
                InspectionRecord.is_deleted == 0,
                InspectionRecord.inspect_time >= start,
                InspectionRecord.inspect_time < end,
            )
        )
        or 0
    )
    confirmed = int(
        db.scalar(
            select(func.count()).select_from(InspectionRecord).where(
                InspectionRecord.is_deleted == 0,
                InspectionRecord.status == 2,
                InspectionRecord.inspect_time >= start,
                InspectionRecord.inspect_time < end,
            )
        ) or 0
    )
    plans = list(
        db.scalars(
            select(MaintenancePlan).where(
                MaintenancePlan.plan_month == month,
            ).order_by(MaintenancePlan.id)
        )
    )
    published = [plan for plan in plans if plan.status == 1]
    orders = list(
        db.scalars(
            select(WorkOrder).where(WorkOrder.created_at >= start, WorkOrder.created_at < end).order_by(WorkOrder.id)
        )
    )
    finished = [order for order in orders if order.status == 1 and order.receipt_no]
    metrics = workorder.loop_metrics(db)

    document = Document()
    style = document.styles["Normal"]
    style.font.name = "微软雅黑"  # type: ignore[reportAttributeAccessIssue]
    style.font.size = Pt(10.5)  # type: ignore[reportAttributeAccessIssue]

    title = document.add_heading("甘谷县道路智慧运维月度报告", level=0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    document.add_paragraph(f"报告月份：{month}")
    document.add_paragraph(f"管养单位：甘谷县交通运输局公路养护管理站")
    document.add_paragraph(f"导出时间：{datetime.now():%Y-%m-%d %H:%M:%S}    导出人：{operator_name}")

    document.add_heading("一、总体指标", level=1)
    table = document.add_table(rows=6, cols=2)
    table.style = "Light Grid Accent 1"
    rows = [
        ("巡查记录数（条）", str(record_total)),
        ("已人工确认（条）", str(confirmed)),
        ("养护建议（条）", f"{len(plans)}（已发布 {len(published)}）"),
        ("本月工单（条）", f"{len(orders)}（完工 {len(finished)}）"),
        ("近30天工单闭环率", f"{metrics['loop_rate_percent']}%"),
        ("数据贯通时延中位数（小时）", str(metrics["lead_time_hours"])),
    ]
    for index, (key, value) in enumerate(rows):
        table.cell(index, 0).text = key
        table.cell(index, 1).text = value

    document.add_heading("二、分路线路况", level=1)
    table = document.add_table(rows=1, cols=5)
    table.style = "Light Grid Accent 1"
    headers = ["县道", "名称", "路面单元数", "平均 PCI", "PCI 分布"]
    for index, header in enumerate(headers):
        table.cell(0, index).text = header
    routes = list(db.scalars(select(Route).where(Route.is_deleted == 0).order_by(Route.route_code)))
    for route in routes:
        overview = pci.route_overview(db, route.route_code)
        cells = table.add_row().cells
        cells[0].text = route.route_code
        cells[1].text = route.route_name
        cells[2].text = str(overview["pavement_units"])
        cells[3].text = str(overview["pci_avg"])
        cells[4].text = "、".join(f"{k}{v}" for k, v in overview["distribution"].items()) or "-"

    document.add_heading("三、重点养护建议（已发布）", level=1)
    if published:
        for plan in published[:15]:
            document.add_paragraph(
                f"· {plan.element_id}（{plan.plan_month}，PCI {plan.pci_value or '-'}，优先级 {plan.priority}）："
                f"{plan.suggestion}　依据 {plan.spec_ref.get('code') if plan.spec_ref else '-'} "
                f"{plan.spec_ref.get('clause') if plan.spec_ref else ''}",
                style="List Bullet",
            )
    else:
        document.add_paragraph("本月无已发布养护建议。")

    document.add_heading("四、工单闭环明细", level=1)
    table = document.add_table(rows=1, cols=5)
    table.style = "Light Grid Accent 1"
    for index, header in enumerate(["工单号", "路段单元", "病害", "状态", "完工回执"]):
        table.cell(0, index).text = header
    status_names = {0: "已派发", 1: "已完工", 2: "已作废"}
    for order in orders[:20]:
        cells = table.add_row().cells
        cells[0].text = order.order_no
        cells[1].text = order.element_id
        cells[2].text = f"{order.distress_type}/{order.severity}"
        cells[3].text = status_names.get(order.status, str(order.status))
        cells[4].text = order.receipt_no or "-"

    document.add_heading("五、数据口径说明", level=1)
    document.add_paragraph(
        "本报告数字均由平台数据库时间戳与业务表自动计算：闭环率 = 近30天中/重工单中已完工且填写回执号的比例；"
        "贯通时延 = median(工单创建时间 − 巡查记录现场时间)。未提供手工填报入口。"
    )

    settings.export_dir.mkdir(parents=True, exist_ok=True)
    filename = f"monthly_report_{month}_{datetime.now():%Y%m%d%H%M%S}.docx"
    path = settings.export_dir / filename
    document.save(str(path))
    return {
        "month": month,
        "filename": filename,
        "download_url": f"{settings.api_prefix}/exports/download/{filename}",
        "size_bytes": path.stat().st_size,
        "summary": {
            "records": record_total,
            "confirmed": confirmed,
            "plans": len(plans),
            "published": len(published),
            "orders": len(orders),
            "finished": len(finished),
            "loop_rate_percent": metrics["loop_rate_percent"],
            "lead_time_hours": metrics["lead_time_hours"],
        },
    }


def report_path(filename: str) -> Path:
    safe = Path(filename).name
    return settings.export_dir / safe