import csv
import io
import uuid
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, File, Query, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import round_fx, round_money, round_qty
from app.core.deps import get_current_user
from app.core.exceptions import bad_request, conflict
from app.core.rbac import CurrentUserContext, enforce_permission, mask_confidential_fields
from app.db.session import get_db
from app.modules.mdm.models import (
    MdmCategory,
    MdmExchangeRate,
    MdmPaymentMethod,
    MdmProduct,
    MdmTax,
    MdmUom,
)

router = APIRouter(prefix="/mdm", tags=["M04 Master Data Management"])


class ProductCreate(BaseModel):
    sku: str = Field(max_length=64)
    barcode: Optional[str] = None
    item_type: str = "STOCKABLE"
    name_en: str
    name_km: str = ""
    category_id: Optional[uuid.UUID] = None
    base_uom_id: Optional[uuid.UUID] = None
    tax_id: Optional[uuid.UUID] = None
    costing_method: str = "WAC"
    sales_price: Decimal = Decimal("0.0000")
    standard_cost: Decimal = Decimal("0.0000")
    reorder_point: Decimal = Decimal("0.000000")
    reorder_qty: Decimal = Decimal("0.000000")
    track_batch: bool = False
    track_serial: bool = False
    requires_qc: bool = False


class TaxCreate(BaseModel):
    code: str
    name_en: str
    name_km: str = ""
    tax_type: str = "VAT"
    rate_pct: Decimal = Decimal("10.000")
    effective_from: date = date(2026, 1, 1)


class FxRateCreate(BaseModel):
    from_currency: str = "USD"
    to_currency: str = "KHR"
    rate_to_base: Decimal
    rate_type: str = "OFFICIAL"
    effective_date: date


class CategoryCreate(BaseModel):
    code: str
    name_en: str
    name_km: str = ""


class UomCreate(BaseModel):
    code: str
    name_en: str
    name_km: str = ""


@router.get("/products")
async def list_products(
    search: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=25, ge=1, le=200),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "mdm.view")
    stmt = select(MdmProduct).where(MdmProduct.company_id == ctx.company_id, MdmProduct.deleted_at.is_(None))
    if search:
        like = f"%{search}%"
        stmt = stmt.where(
            MdmProduct.sku.ilike(like)
            | MdmProduct.name_en.ilike(like)
            | MdmProduct.name_km.ilike(like)
            | MdmProduct.barcode.ilike(like)
        )
    stmt = stmt.offset((page - 1) * limit).limit(limit)
    res = await db.execute(stmt)
    items = []
    for p in res.scalars().all():
        row = {
            "id": str(p.id),
            "sku": p.sku,
            "barcode": p.barcode,
            "item_type": p.item_type,
            "name_en": p.name_en,
            "name_km": p.name_km,
            "costing_method": p.costing_method,
            "sales_price": str(p.sales_price),
            "standard_cost": str(p.standard_cost),
            "reorder_point": str(p.reorder_point),
            "is_active": p.is_active,
        }
        items.append(mask_confidential_fields(row, ctx))
    return {"items": items, "page": page, "limit": limit}


@router.post("/products", status_code=201)
async def create_product(
    payload: ProductCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "mdm.create")
    exists = await db.execute(
        select(MdmProduct).where(MdmProduct.company_id == ctx.company_id, MdmProduct.sku == payload.sku)
    )
    if exists.scalar_one_or_none():
        raise conflict(f"SKU {payload.sku} already exists")
    prod = MdmProduct(
        company_id=ctx.company_id,
        sku=payload.sku,
        barcode=payload.barcode or payload.sku,
        item_type=payload.item_type,
        name_en=payload.name_en,
        name_km=payload.name_km,
        category_id=payload.category_id,
        base_uom_id=payload.base_uom_id,
        tax_id=payload.tax_id,
        costing_method=payload.costing_method,
        sales_price=round_money(payload.sales_price),
        standard_cost=round_money(payload.standard_cost),
        reorder_point=round_qty(payload.reorder_point),
        reorder_qty=round_qty(payload.reorder_qty),
        track_batch=payload.track_batch,
        track_serial=payload.track_serial,
        requires_qc=payload.requires_qc,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(prod)
    await db.commit()
    return {"id": str(prod.id), "sku": prod.sku, "costing_method": prod.costing_method}


@router.post("/import/products")
async def import_products_csv(
    dry_run: bool = True,
    file: UploadFile = File(...),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """FR-043: Dry-run validation and atomic CSV import for Products."""
    enforce_permission(ctx, "mdm.manage")
    raw = (await file.read()).decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(raw))
    errors = []
    staged: list[MdmProduct] = []
    for idx, row in enumerate(reader, start=2):
        sku = (row.get("sku") or "").strip()
        name_en = (row.get("name_en") or "").strip()
        if not sku or not name_en:
            errors.append({"line": idx, "error": "Missing required sku or name_en"})
            continue
        try:
            price = round_money(Decimal(row.get("sales_price") or "0"))
            cost = round_money(Decimal(row.get("standard_cost") or "0"))
        except Exception:
            errors.append({"line": idx, "error": "Invalid decimal price/cost"})
            continue
        staged.append(
            MdmProduct(
                company_id=ctx.company_id,
                sku=sku,
                barcode=(row.get("barcode") or sku).strip(),
                name_en=name_en,
                name_km=(row.get("name_km") or "").strip(),
                costing_method=(row.get("costing_method") or "WAC").strip(),
                sales_price=price,
                standard_cost=cost,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
        )
    if dry_run or errors:
        return {"dry_run": dry_run, "valid_rows": len(staged), "imported": 0, "errors": errors}
    for p in staged:
        db.add(p)
    await db.commit()
    return {"dry_run": False, "imported": len(staged), "errors": []}


@router.get("/categories")
async def list_categories(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(MdmCategory).where(MdmCategory.company_id == ctx.company_id))
    return [{"id": str(c.id), "code": c.code, "name_en": c.name_en, "name_km": c.name_km} for c in res.scalars().all()]


@router.post("/categories", status_code=201)
async def create_category(
    payload: CategoryCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "mdm.create")
    c = MdmCategory(company_id=ctx.company_id, code=payload.code, name_en=payload.name_en, name_km=payload.name_km)
    db.add(c)
    await db.commit()
    return {"id": str(c.id), "code": c.code}


@router.get("/uoms")
async def list_uoms(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(MdmUom).where(MdmUom.company_id == ctx.company_id))
    return [{"id": str(u.id), "code": u.code, "name_en": u.name_en, "name_km": u.name_km} for u in res.scalars().all()]


@router.post("/uoms", status_code=201)
async def create_uom(
    payload: UomCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "mdm.create")
    u = MdmUom(company_id=ctx.company_id, code=payload.code, name_en=payload.name_en, name_km=payload.name_km)
    db.add(u)
    await db.commit()
    return {"id": str(u.id), "code": u.code}


@router.get("/taxes")
async def list_taxes(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(MdmTax).where(MdmTax.company_id == ctx.company_id))
    return [
        {
            "id": str(t.id),
            "code": t.code,
            "name_en": t.name_en,
            "tax_type": t.tax_type,
            "rate_pct": str(t.rate_pct),
            "effective_from": t.effective_from.isoformat(),
        }
        for t in res.scalars().all()
    ]


@router.post("/taxes", status_code=201)
async def create_tax(
    payload: TaxCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "mdm.create")
    tax = MdmTax(
        company_id=ctx.company_id,
        code=payload.code,
        name_en=payload.name_en,
        name_km=payload.name_km,
        tax_type=payload.tax_type,
        rate_pct=payload.rate_pct,
        effective_from=payload.effective_from,
    )
    db.add(tax)
    await db.commit()
    return {"id": str(tax.id), "code": tax.code, "rate_pct": str(tax.rate_pct)}


@router.get("/exchange-rates")
async def list_exchange_rates(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        select(MdmExchangeRate)
        .where(MdmExchangeRate.company_id == ctx.company_id)
        .order_by(MdmExchangeRate.effective_date.desc())
    )
    return [
        {
            "id": str(fx.id),
            "from_currency": fx.from_currency,
            "to_currency": fx.to_currency,
            "rate_to_base": str(fx.rate_to_base),
            "rate_type": fx.rate_type,
            "effective_date": fx.effective_date.isoformat(),
        }
        for fx in res.scalars().all()
    ]


@router.post("/exchange-rates", status_code=201)
async def create_exchange_rate(
    payload: FxRateCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "mdm.create")
    if payload.rate_to_base <= Decimal("0"):
        raise bad_request("Exchange rate must be strictly positive")
    fx = MdmExchangeRate(
        company_id=ctx.company_id,
        from_currency=payload.from_currency,
        to_currency=payload.to_currency,
        rate_to_base=round_fx(payload.rate_to_base),
        rate_type=payload.rate_type,
        effective_date=payload.effective_date,
    )
    db.add(fx)
    await db.commit()
    return {"id": str(fx.id), "rate_to_base": str(fx.rate_to_base)}


@router.get("/payment-methods")
async def list_payment_methods(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(MdmPaymentMethod).where(MdmPaymentMethod.company_id == ctx.company_id))
    return [
        {
            "id": str(pm.id),
            "code": pm.code,
            "name_en": pm.name_en,
            "currency": pm.currency,
            "is_khqr": pm.is_khqr,
        }
        for pm in res.scalars().all()
    ]
