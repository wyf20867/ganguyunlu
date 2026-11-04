"""月报导出。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user, require_roles
from app.core.errors import BizError
from app.models.entities import User
from app.services import audit, exporter

router = APIRouter(prefix="/exports", tags=["导出"])


class MonthlyReportRequest(BaseModel):
    month: str = Field(..., pattern=r"^\d{4}-\d{2}$")


@router.post("/monthly-report", summary="生成月度报告 DOCX")
def monthly_report(
    payload: MonthlyReportRequest,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_roles("approver", "admin")),
):
    cached = audit.cached_idempotent(db, request, "exports.monthly")
    if cached:
        return cached
    data = exporter.build_monthly_report(db, payload.month, user.real_name or user.username)
    audit.write_operation(db, request, user, "export", payload.month, payload.model_dump(), data, 0)
    payload_out = {"code": 0, "message": "ok", "data": data}
    audit.store_idempotent(db, request, "exports.monthly", payload_out)
    return payload_out


@router.get("/download/{filename}", summary="下载导出文件")
def download(filename: str, user: User = Depends(get_current_user)):
    path = exporter.report_path(filename)
    if not path.exists() or path.suffix != ".docx":
        raise BizError(4004, "导出文件不存在", 404)
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=filename,
    )
