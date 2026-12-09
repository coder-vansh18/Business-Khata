from datetime import date, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import BusinessContext, get_business_context
from app.core.database import get_db
from app.models.accounting import AuditLog
from app.schemas.reports import DailyKhataOut, DashboardOut
from app.services.export_service import generate_report_excel, generate_report_pdf
from app.services.report_service import (
    get_comprehensive_report,
    get_daily_khata,
    get_dashboard_metrics,
)

router = APIRouter(tags=["Reports & Khata"])


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(
    target_date: Optional[date] = Query(default=None),
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    return get_dashboard_metrics(db, ctx.business_id, target_date or date.today())


@router.get("/daily-khata", response_model=DailyKhataOut)
def daily_khata(
    target_date: Optional[date] = Query(default=None),
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    return get_daily_khata(db, ctx.business_id, target_date or date.today())


def _resolve_dates(preset: Optional[str], start_date: Optional[date], end_date: Optional[date]) -> tuple[date, date]:
    today = date.today()
    if start_date and end_date:
        return start_date, end_date
    if preset == "today":
        return today, today
    if preset == "yesterday":
        y = today - timedelta(days=1)
        return y, y
    if preset == "this_week":
        return today - timedelta(days=today.weekday()), today
    if preset == "previous_month":
        first_this = today.replace(day=1)
        last_prev = first_this - timedelta(days=1)
        return last_prev.replace(day=1), last_prev
    if preset == "financial_year":
        fy_year = today.year if today.month >= 4 else today.year - 1
        return date(fy_year, 4, 1), today
    # default: this_month
    return today.replace(day=1), today


@router.get("/reports")
def comprehensive_reports(
    preset: Optional[str] = Query(default="this_month"),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    s, e = _resolve_dates(preset, start_date, end_date)
    return get_comprehensive_report(db, ctx.business_id, s, e)


@router.get("/reports/export/pdf")
def export_reports_pdf(
    preset: Optional[str] = Query(default="this_month"),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    s, e = _resolve_dates(preset, start_date, end_date)
    data = get_comprehensive_report(db, ctx.business_id, s, e)
    pdf_bytes = generate_report_pdf(data, ctx.business.name)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="business-report-{s}-to-{e}.pdf"'},
    )


@router.get("/reports/export/excel")
def export_reports_excel(
    preset: Optional[str] = Query(default="this_month"),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    s, e = _resolve_dates(preset, start_date, end_date)
    data = get_comprehensive_report(db, ctx.business_id, s, e)
    xlsx_bytes = generate_report_excel(data, ctx.business.name)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="business-report-{s}-to-{e}.xlsx"'},
    )


@router.get("/audit-logs")
def get_audit_logs(
    limit: int = Query(default=50, le=200),
    ctx: BusinessContext = Depends(get_business_context),
    db: Session = Depends(get_db),
):
    logs = db.scalars(
        select(AuditLog)
        .where(AuditLog.business_id == ctx.business_id)
        .order_by(AuditLog.created_at.desc())
        .limit(limit)
    ).all()
    return [
        {
            "id": str(l.id),
            "action": l.action,
            "entity_type": l.entity_type,
            "entity_id": str(l.entity_id),
            "summary": l.summary,
            "created_at": l.created_at.isoformat(),
        }
        for l in logs
    ]
