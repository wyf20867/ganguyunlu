"""运营看板。"""
from __future__ import annotations

from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.deps import get_current_user
from app.models.entities import (
    AgentRun,
    InspectionRecord,
    KnowledgeChunk,
    MaintenancePlan,
    Route,
    RouteElement,
    User,
    WorkOrder,
)
from app.services import llm, pci, workorder
from app.services.common import fmt_dt

router = APIRouter(prefix="/dashboard", tags=["运营看板"])


@router.get("/overview", summary="闭环率、贯通时延、待办数、月度记录量")
def overview(
    window_days: int = Query(30, ge=7, le=365),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    now = datetime.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = today_start.replace(day=1)
    metrics = workorder.loop_metrics(db, window_days)

    total_records = int(
        db.scalar(select(func.count()).select_from(InspectionRecord).where(InspectionRecord.is_deleted == 0)) or 0
    )
    today_records = int(
        db.scalar(
            select(func.count()).select_from(InspectionRecord).where(
                InspectionRecord.is_deleted == 0, InspectionRecord.inspect_time >= today_start
            )
        ) or 0
    )
    month_records = int(
        db.scalar(
            select(func.count()).select_from(InspectionRecord).where(
                InspectionRecord.is_deleted == 0, InspectionRecord.inspect_time >= month_start
            )
        ) or 0
    )
    pending_records = int(
        db.scalar(
            select(func.count()).select_from(InspectionRecord).where(
                InspectionRecord.is_deleted == 0, InspectionRecord.status.in_([0, 1])
            )
        ) or 0
    )
    manual_records = int(
        db.scalar(
            select(func.count()).select_from(InspectionRecord).where(
                InspectionRecord.is_deleted == 0, InspectionRecord.need_manual == 1, InspectionRecord.status.in_([0, 1])
            )
        ) or 0
    )
    pending_plans = int(db.scalar(select(func.count()).select_from(MaintenancePlan).where(MaintenancePlan.status == 0)) or 0)
    open_orders = int(db.scalar(select(func.count()).select_from(WorkOrder).where(WorkOrder.status == 0)) or 0)
    confirmed = int(
        db.scalar(select(func.count()).select_from(InspectionRecord).where(InspectionRecord.status == 2)) or 0
    )
    attach_rate = round(confirmed / total_records, 4) if total_records else 0.0

    # 近 12 个月记录量
    monthly = []
    for offset in range(11, -1, -1):
        year = now.year
        month = now.month - offset
        while month <= 0:
            month += 12
            year -= 1
        start = datetime(year, month, 1)
        end = datetime(year + (month == 12), 1 if month == 12 else month + 1, 1)
        count = int(
            db.scalar(
                select(func.count()).select_from(InspectionRecord).where(
                    InspectionRecord.is_deleted == 0,
                    InspectionRecord.inspect_time >= start,
                    InspectionRecord.inspect_time < end,
                )
            ) or 0
        )
        monthly.append({"month": f"{year}-{month:02d}", "records": count})

    routes = list(db.scalars(select(Route).where(Route.is_deleted == 0).order_by(Route.route_code)))
    risk = []
    for route in routes:
        summary = pci.route_overview(db, route.route_code)
        risk.append(
            {
                "route_code": route.route_code,
                "route_name": route.route_name,
                "length_km": float(route.length_km),
                "pci_avg": summary["pci_avg"],
                "pci_min": summary["pci_min"],
                "pavement_units": summary["pavement_units"],
                "distribution": summary["distribution"],
            }
        )

    low_elements = list(
        db.scalars(
            select(RouteElement)
            .where(
                RouteElement.is_deleted == 0,
                RouteElement.component_type == "PAVEMENT",
                RouteElement.pci_value.isnot(None),
                RouteElement.pci_value < 70,
            )
            .order_by(RouteElement.pci_value)
            .limit(8)
        )
    )
    recent_records = list(
        db.scalars(
            select(InspectionRecord)
            .where(InspectionRecord.is_deleted == 0)
            .order_by(InspectionRecord.inspect_time.desc())
            .limit(6)
        )
    )
    recent_orders = list(db.scalars(select(WorkOrder).order_by(WorkOrder.id.desc()).limit(6)))

    knowledge_chunks = int(
        db.scalar(select(func.count()).select_from(KnowledgeChunk).where(KnowledgeChunk.is_deleted == 0)) or 0
    )
    agent_runs = int(db.scalar(select(func.count()).select_from(AgentRun)) or 0)

    return {
        "code": 0,
        "message": "ok",
        "data": {
            "generated_at": fmt_dt(now),
            "loop": metrics,
            "counts": {
                "records": total_records,
                "today_records": today_records,
                "month_records": month_records,
                "pending_records": pending_records,
                "manual_records": manual_records,
                "confirmed_records": confirmed,
                "pending_plans": pending_plans,
                "open_orders": open_orders,
                "attach_rate_percent": round(attach_rate * 100, 1),
            },
            "monthly_records": monthly,
            "route_risk": risk,
            "low_pci_elements": [
                {
                    "element_id": row.element_id,
                    "route_code": row.route_code,
                    "pci": float(row.pci_value or 0),
                    "stk_range": f"{row.start_stk}-{row.end_stk}",
                }
                for row in low_elements
            ],
            "recent_records": [
                {
                    "record_id": row.record_id,
                    "route_code": row.route_code,
                    "stk": row.stk_raw,
                    "status": row.status,
                    "need_manual": row.need_manual,
                    "inspect_time": fmt_dt(row.inspect_time),
                }
                for row in recent_records
            ],
            "recent_orders": [
                {
                    "order_no": row.order_no,
                    "element_id": row.element_id,
                    "status": row.status,
                    "severity": row.severity,
                    "finished_at": fmt_dt(row.finished_at),
                }
                for row in recent_orders
            ],
            "knowledge": {
                "chunks": knowledge_chunks,
                "agent_runs": agent_runs,
                "llm_enabled": settings.rag_llm.enabled,
                "llm_provider": llm.provider(settings.rag_llm) if settings.rag_llm.enabled else None,
                "llm_model": settings.rag_llm.model or None,
            },
        },
    }