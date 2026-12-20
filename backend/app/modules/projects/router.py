import uuid
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import round_money
from app.core.deps import get_current_user
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.admin.service import next_document_number
from app.modules.projects.models import PrjProject, PrjTimesheet

router = APIRouter(prefix="/projects", tags=["M12 Projects & Services (Optional)"])


class ProjectCreate(BaseModel):
    name_en: str
    customer_id: Optional[uuid.UUID] = None
    budget_base: Decimal = Decimal("0.0000")
    start_date: date


class TimesheetCreate(BaseModel):
    project_id: uuid.UUID
    employee_id: uuid.UUID
    work_date: date
    hours: Decimal
    hourly_bill_rate_base: Decimal = Decimal("25.0000")
    is_billable: bool = True


@router.get("")
async def list_projects(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "projects.view")
    res = await db.execute(select(PrjProject).where(PrjProject.company_id == ctx.company_id))
    return [
        {
            "id": str(p.id),
            "project_code": p.project_code,
            "name_en": p.name_en,
            "budget_base": str(p.budget_base),
            "start_date": p.start_date.isoformat() if p.start_date else None,
            "end_date": p.end_date.isoformat() if p.end_date else None,
            "status": p.status,
        }
        for p in res.scalars().all()
    ]


@router.post("", status_code=201)
async def create_project(payload: ProjectCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "projects.create")
    code = await next_document_number(db, ctx.company_id, "PRJ", prefix="PRJ", year=payload.start_date.year)
    p = PrjProject(
        company_id=ctx.company_id,
        project_code=code,
        name_en=payload.name_en,
        customer_id=payload.customer_id,
        budget_base=round_money(payload.budget_base),
        start_date=payload.start_date,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(p)
    await db.commit()
    return {"id": str(p.id), "project_code": p.project_code}


@router.post("/timesheets", status_code=201)
async def log_timesheet(payload: TimesheetCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    ts = PrjTimesheet(
        company_id=ctx.company_id,
        project_id=payload.project_id,
        employee_id=payload.employee_id,
        work_date=payload.work_date,
        hours=payload.hours,
        hourly_bill_rate_base=round_money(payload.hourly_bill_rate_base),
        is_billable=payload.is_billable,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(ts)
    await db.commit()
    return {"id": str(ts.id)}
