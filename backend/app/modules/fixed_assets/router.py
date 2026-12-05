import uuid
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, round_money
from app.core.deps import get_current_user
from app.core.exceptions import bad_request, not_found
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.accounting.engine import JournalLineInput, post_journal_entry
from app.modules.admin.service import next_document_number
from app.modules.fixed_assets.models import FamAsset, FamAssetTransaction, FamDepreciationSchedule

router = APIRouter(prefix="/fixed-assets", tags=["M19 Fixed Assets (Optional)"])


class AssetCreate(BaseModel):
    name_en: str
    name_km: str = ""
    category: str = "EQUIPMENT"
    acquisition_date: date
    acquisition_cost_base: Decimal
    salvage_value_base: Decimal = Decimal("0.0000")
    useful_life_months: int = 60
    depreciation_method: str = "STRAIGHT_LINE"


@router.get("")
async def list_assets(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "fixed_assets.view")
    res = await db.execute(select(FamAsset).where(FamAsset.company_id == ctx.company_id))
    return [
        {
            "id": str(a.id),
            "asset_code": a.asset_code,
            "name_en": a.name_en,
            "acquisition_cost_base": str(a.acquisition_cost_base),
            "accumulated_depr_base": str(a.accumulated_depr_base),
            "net_book_value_base": str(round_money(a.acquisition_cost_base - a.accumulated_depr_base)),
            "status": a.status,
        }
        for a in res.scalars().all()
    ]


@router.post("", status_code=201)
async def create_asset(payload: AssetCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "fixed_assets.create")
    code = await next_document_number(db, ctx.company_id, "FA", prefix="FA", year=payload.acquisition_date.year)
    asset = FamAsset(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        asset_code=code,
        name_en=payload.name_en,
        name_km=payload.name_km,
        category=payload.category,
        acquisition_date=payload.acquisition_date,
        acquisition_cost_base=round_money(payload.acquisition_cost_base),
        salvage_value_base=round_money(payload.salvage_value_base),
        useful_life_months=payload.useful_life_months,
        depreciation_method=payload.depreciation_method,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(asset)
    await db.flush()
    db.add(
        FamAssetTransaction(
            company_id=ctx.company_id,
            asset_id=asset.id,
            txn_type="ACQUIRE",
            txn_date=payload.acquisition_date,
            amount_base=round_money(payload.acquisition_cost_base),
            created_by=ctx.user_id,
            updated_by=ctx.user_id,
        )
    )
    await db.commit()
    return {"id": str(asset.id), "asset_code": asset.asset_code}


@router.post("/depreciation/run")
async def run_monthly_depreciation(
    posting_date: date,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """BR-023 / Table 8.2 #13: Compute monthly depreciation, log schedule rows & post balanced GL entry."""
    enforce_permission(ctx, "fixed_assets.post")
    assets = (
        await db.execute(select(FamAsset).where(FamAsset.company_id == ctx.company_id, FamAsset.status == "ACTIVE"))
    ).scalars().all()

    total_depr = ZERO_MONEY
    charged_items: list[tuple[FamAsset, Decimal]] = []
    for a in assets:
        depreciable = round_money(a.acquisition_cost_base - a.salvage_value_base)
        remaining = round_money(depreciable - a.accumulated_depr_base)
        if remaining <= ZERO_MONEY:
            a.status = "FULLY_DEPRECIATED"
            continue
        monthly = round_money(depreciable / Decimal(a.useful_life_months))
        charge = min(monthly, remaining)
        a.accumulated_depr_base = round_money(a.accumulated_depr_base + charge)
        if a.accumulated_depr_base >= depreciable:
            a.status = "FULLY_DEPRECIATED"
        total_depr = round_money(total_depr + charge)
        charged_items.append((a, charge))

    je_id = None
    if total_depr > ZERO_MONEY:
        je = await post_journal_entry(
            db,
            company_id=ctx.company_id,
            branch_id=ctx.active_branch_id,
            actor_id=ctx.user_id,
            posting_date=posting_date,
            description=f"Monthly Fixed Asset Depreciation ({posting_date.strftime('%Y-%m')})",
            lines=[
                JournalLineInput(account_code="6410", debit_base=total_depr),
                JournalLineInput(account_code="1590", credit_base=total_depr),
            ],
            source_type="FA_DEPRECIATION",
            source_id=uuid.uuid5(ctx.company_id, posting_date.strftime("%Y-%m")),
        )
        je_id = je.id
    for a, charge in charged_items:
        nbv = round_money(a.acquisition_cost_base - a.accumulated_depr_base)
        db.add(
            FamDepreciationSchedule(
                company_id=ctx.company_id,
                asset_id=a.id,
                period_date=posting_date,
                depreciation_base=charge,
                accumulated_base=a.accumulated_depr_base,
                net_book_value_base=nbv,
                is_posted=True,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
        )
        db.add(
            FamAssetTransaction(
                company_id=ctx.company_id,
                asset_id=a.id,
                txn_type="DEPRECIATE",
                txn_date=posting_date,
                amount_base=charge,
                journal_entry_id=je_id,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
        )
    await db.commit()
    return {"total_depreciation_base": str(total_depr), "journal_entry_id": str(je_id) if je_id else None}
