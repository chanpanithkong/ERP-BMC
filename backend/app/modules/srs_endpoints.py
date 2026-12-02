"""SRS v1.0 Platform & Master Alias Endpoints (/platform, /master)."""

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.core.exceptions import forbidden
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.mdm.models import MdmCategory, MdmExchangeRate, MdmPaymentMethod, MdmProduct, MdmTax, MdmUom
from app.modules.org.models import OrgTenant

platform_router = APIRouter(prefix="/platform", tags=["M24 Platform & Tenants"])
master_router = APIRouter(prefix="/master", tags=["M04 Master Data (SRS Alias)"])


class TenantCreate(BaseModel):
    code: str
    name: str
    plan_code: str = "ENTERPRISE"
    max_companies: int = 10
    max_users: int = 500


@platform_router.get("/tenants")
async def list_tenants(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if not ctx.is_super_admin:
        enforce_permission(ctx, "platform.view")
    res = await db.execute(select(OrgTenant).order_by(OrgTenant.code.asc()))
    return [
        {
            "id": str(t.id),
            "code": t.code,
            "name": t.name,
            "plan_code": t.plan_code,
            "status": t.status,
            "max_companies": t.max_companies,
            "max_users": t.max_users,
        }
        for t in res.scalars().all()
    ]


@platform_router.post("/tenants", status_code=201)
async def create_tenant(
    payload: TenantCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not ctx.is_super_admin:
        raise forbidden("Only SUPER_ADMIN may provision tenants")
    t = OrgTenant(
        code=payload.code,
        name=payload.name,
        plan_code=payload.plan_code,
        max_companies=payload.max_companies,
        max_users=payload.max_users,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(t)
    await db.commit()
    return {"id": str(t.id), "code": t.code, "name": t.name, "status": t.status}


@master_router.get("/products")
async def master_products(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "mdm.view")
    rows = (await db.execute(select(MdmProduct).where(MdmProduct.company_id == ctx.company_id, MdmProduct.deleted_at.is_(None)))).scalars().all()
    return [{"id": str(p.id), "sku": p.sku, "name_en": p.name_en, "name_km": p.name_km, "costing_method": p.costing_method, "sales_price": str(p.sales_price)} for p in rows]


@master_router.get("/categories")
async def master_categories(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "mdm.view")
    rows = (await db.execute(select(MdmCategory).where(MdmCategory.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(c.id), "code": c.code, "name_en": c.name_en, "name_km": c.name_km} for c in rows]


@master_router.get("/uoms")
async def master_uoms(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "mdm.view")
    rows = (await db.execute(select(MdmUom).where(MdmUom.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(u.id), "code": u.code, "name_en": u.name_en, "name_km": u.name_km} for u in rows]


@master_router.get("/taxes")
async def master_taxes(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "mdm.view")
    rows = (await db.execute(select(MdmTax).where(MdmTax.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(t.id), "code": t.code, "name_en": t.name_en, "tax_type": t.tax_type, "rate_pct": str(t.rate_pct)} for t in rows]


@master_router.get("/currencies")
async def master_currencies(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "mdm.view")
    rows = (await db.execute(select(MdmExchangeRate).where(MdmExchangeRate.company_id == ctx.company_id).order_by(MdmExchangeRate.rate_date.desc()).limit(50))).scalars().all()
    return [{"id": str(r.id), "from_currency": r.from_currency, "to_currency": r.to_currency, "rate": str(r.rate), "rate_date": r.rate_date.isoformat()} for r in rows]


@master_router.get("/payments")
async def master_payment_methods(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "mdm.view")
    rows = (await db.execute(select(MdmPaymentMethod).where(MdmPaymentMethod.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(p.id), "code": p.code, "name_en": p.name_en, "name_km": p.name_km} for p in rows]
