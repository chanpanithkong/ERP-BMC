import calendar
import uuid
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.core.exceptions import bad_request, conflict, not_found
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.accounting.models import AccFiscalPeriod
from app.modules.admin.service import write_audit_log
from app.modules.org.models import OrgBranch, OrgCompany, OrgCostCenter, OrgDepartment

router = APIRouter(prefix="/org", tags=["M03 Organization & Fiscal Periods"])


class CompanyCreate(BaseModel):
    code: str
    legal_name_en: str
    legal_name_km: str = ""
    vat_tin: Optional[str] = None
    base_currency: str = "USD"
    address_en: Optional[str] = None
    address_km: Optional[str] = None


class BranchCreate(BaseModel):
    code: str
    name_en: str
    name_km: str = ""
    phone: Optional[str] = None
    address_en: Optional[str] = None


class DeptCreate(BaseModel):
    code: str
    name_en: str
    name_km: str = ""
    parent_id: Optional[uuid.UUID] = None


class CostCenterCreate(BaseModel):
    code: str
    name_en: str
    name_km: str = ""
    department_id: Optional[uuid.UUID] = None


class FiscalYearGenerateRequest(BaseModel):
    fiscal_year: int


@router.get("/companies")
async def list_companies(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    stmt = select(OrgCompany).where(OrgCompany.deleted_at.is_(None))
    if not ctx.is_super_admin:
        stmt = stmt.where(OrgCompany.id == ctx.company_id)
    res = await db.execute(stmt)
    return [
        {
            "id": str(c.id),
            "code": c.code,
            "legal_name_en": c.legal_name_en,
            "legal_name_km": c.legal_name_km,
            "vat_tin": c.vat_tin,
            "base_currency": c.base_currency,
            "base_currency_locked": c.base_currency_locked,
            "allow_negative_stock": c.allow_negative_stock,
        }
        for c in res.scalars().all()
    ]


@router.post("/companies", status_code=201)
async def create_company(
    payload: CompanyCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "org.manage")
    existing = await db.execute(select(OrgCompany).where(OrgCompany.code == payload.code))
    if existing.scalar_one_or_none():
        raise conflict("Company code already exists")
    comp = OrgCompany(
        code=payload.code,
        legal_name_en=payload.legal_name_en,
        legal_name_km=payload.legal_name_km,
        vat_tin=payload.vat_tin,
        base_currency=payload.base_currency,
        address_en=payload.address_en,
        address_km=payload.address_km,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(comp)
    await db.commit()
    return {"id": str(comp.id), "code": comp.code, "base_currency": comp.base_currency}


@router.get("/branches")
async def list_branches(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        select(OrgBranch).where(OrgBranch.company_id == ctx.company_id, OrgBranch.deleted_at.is_(None))
    )
    return [
        {"id": str(b.id), "code": b.code, "name_en": b.name_en, "name_km": b.name_km, "phone": b.phone}
        for b in res.scalars().all()
    ]


@router.post("/branches", status_code=201)
async def create_branch(
    payload: BranchCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "org.manage")
    branch = OrgBranch(
        company_id=ctx.company_id,
        code=payload.code,
        name_en=payload.name_en,
        name_km=payload.name_km,
        phone=payload.phone,
        address_en=payload.address_en,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(branch)
    await db.commit()
    return {"id": str(branch.id), "code": branch.code, "name_en": branch.name_en}


@router.get("/departments")
async def list_departments(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(OrgDepartment).where(OrgDepartment.company_id == ctx.company_id))
    return [{"id": str(d.id), "code": d.code, "name_en": d.name_en, "name_km": d.name_km} for d in res.scalars().all()]


@router.post("/departments", status_code=201)
async def create_department(
    payload: DeptCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "org.manage")
    dept = OrgDepartment(
        company_id=ctx.company_id,
        code=payload.code,
        name_en=payload.name_en,
        name_km=payload.name_km,
        parent_id=payload.parent_id,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(dept)
    await db.commit()
    return {"id": str(dept.id), "code": dept.code}


@router.get("/cost-centers")
async def list_cost_centers(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(OrgCostCenter).where(OrgCostCenter.company_id == ctx.company_id))
    return [{"id": str(cc.id), "code": cc.code, "name_en": cc.name_en} for cc in res.scalars().all()]


@router.post("/cost-centers", status_code=201)
async def create_cost_center(
    payload: CostCenterCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "org.manage")
    cc = OrgCostCenter(
        company_id=ctx.company_id,
        code=payload.code,
        name_en=payload.name_en,
        name_km=payload.name_km,
        department_id=payload.department_id,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(cc)
    await db.commit()
    return {"id": str(cc.id), "code": cc.code}


@router.get("/periods")
async def list_periods(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        select(AccFiscalPeriod)
        .where(AccFiscalPeriod.company_id == ctx.company_id)
        .order_by(AccFiscalPeriod.fiscal_year.desc(), AccFiscalPeriod.period_number.asc())
    )
    return [
        {
            "id": str(p.id),
            "fiscal_year": p.fiscal_year,
            "period_number": p.period_number,
            "period_code": p.period_code,
            "start_date": p.start_date.isoformat(),
            "end_date": p.end_date.isoformat(),
            "status": p.status,
        }
        for p in res.scalars().all()
    ]


@router.post("/periods/generate", status_code=201)
async def generate_fiscal_periods(
    payload: FiscalYearGenerateRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "org.period")
    created = []
    for month in range(1, 13):
        code = f"{payload.fiscal_year}-{month:02d}"
        exists = await db.execute(
            select(AccFiscalPeriod).where(
                AccFiscalPeriod.company_id == ctx.company_id, AccFiscalPeriod.period_code == code
            )
        )
        if exists.scalar_one_or_none():
            continue
        last_day = calendar.monthrange(payload.fiscal_year, month)[1]
        p = AccFiscalPeriod(
            company_id=ctx.company_id,
            fiscal_year=payload.fiscal_year,
            period_number=month,
            period_code=code,
            start_date=date(payload.fiscal_year, month, 1),
            end_date=date(payload.fiscal_year, month, last_day),
            status="OPEN",
            created_by=ctx.user_id,
            updated_by=ctx.user_id,
        )
        db.add(p)
        created.append(code)
    await db.commit()
    return {"created_periods": created}


@router.post("/periods/{period_id}/close")
async def close_period(
    period_id: uuid.UUID,
    lock_permanently: bool = False,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "org.period")
    res = await db.execute(
        select(AccFiscalPeriod).where(AccFiscalPeriod.id == period_id, AccFiscalPeriod.company_id == ctx.company_id)
    )
    period = res.scalar_one_or_none()
    if not period:
        raise not_found("Fiscal Period", period_id)
    if period.status == "LOCKED":
        raise bad_request("Period is already permanently LOCKED")
    period.status = "LOCKED" if lock_permanently else "SOFT_CLOSED"
    await write_audit_log(
        db,
        company_id=ctx.company_id,
        actor_id=ctx.user_id,
        entity_type="acc_fiscal_periods",
        entity_id=period.id,
        action="CLOSE_PERIOD",
        before_after={"period_code": period.period_code, "status": period.status},
    )
    await db.commit()
    return {"id": str(period.id), "period_code": period.period_code, "status": period.status}


@router.post("/periods/{period_id}/reopen")
async def reopen_period(
    period_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "org.period")
    res = await db.execute(
        select(AccFiscalPeriod).where(AccFiscalPeriod.id == period_id, AccFiscalPeriod.company_id == ctx.company_id)
    )
    period = res.scalar_one_or_none()
    if not period:
        raise not_found("Fiscal Period", period_id)
    if period.status == "LOCKED":
        raise bad_request("LOCKED fiscal period cannot be reopened (BR-020)")
    period.status = "OPEN"
    await write_audit_log(
        db,
        company_id=ctx.company_id,
        actor_id=ctx.user_id,
        entity_type="acc_fiscal_periods",
        entity_id=period.id,
        action="REOPEN_PERIOD",
        before_after={"period_code": period.period_code, "status": "OPEN"},
    )
    await db.commit()
    return {"id": str(period.id), "period_code": period.period_code, "status": period.status}
