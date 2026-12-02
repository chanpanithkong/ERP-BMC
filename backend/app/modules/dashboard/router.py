import json
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, round_money
from app.core.deps import get_current_user
from app.core.rbac import CurrentUserContext, enforce_permission
from app.core.redis_client import redis_manager
from app.db.session import get_db
from app.modules.accounting.models import AccAccount, AccJournalEntry, AccJournalLine
from app.modules.approvals.models import AprInstance
from app.modules.inventory.models import InvStockBalance
from app.modules.mdm.models import MdmProduct
from app.modules.purchasing.models import PurSupplierBill
from app.modules.sales.models import SalesInvoice

router = APIRouter(prefix="/dashboard", tags=["M01 Executive Dashboard"])


@router.get("/summary")
async def dashboard_summary(
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """FR-001..FR-010: Role & company-scoped KPI summary with Redis 60s caching."""
    enforce_permission(ctx, "dashboard.view")
    cache_key = f"dash:{ctx.company_id}:{ctx.active_branch_id or 'all'}"
    cache = await redis_manager.get_client()
    cached = await cache.get(cache_key)
    if cached:
        return json.loads(cached)

    # GL aggregation by account type
    gl_rows = (
        await db.execute(
            select(
                AccAccount.account_type,
                AccAccount.code,
                func.coalesce(func.sum(AccJournalLine.debit_base), 0).label("dr"),
                func.coalesce(func.sum(AccJournalLine.credit_base), 0).label("cr"),
            )
            .join(AccJournalLine, AccJournalLine.account_id == AccAccount.id)
            .join(AccJournalEntry, AccJournalEntry.id == AccJournalLine.journal_entry_id)
            .where(AccAccount.company_id == ctx.company_id, AccJournalEntry.status == "POSTED")
            .group_by(AccAccount.account_type, AccAccount.code)
        )
    ).all()

    revenue = ZERO_MONEY
    cogs = ZERO_MONEY
    expenses = ZERO_MONEY
    cash_bank = ZERO_MONEY
    inv_val = ZERO_MONEY
    for r in gl_rows:
        dr = Decimal(str(r.dr))
        cr = Decimal(str(r.cr))
        if r.account_type == "REVENUE":
            revenue = round_money(revenue + (cr - dr))
        elif r.account_type == "COGS":
            cogs = round_money(cogs + (dr - cr))
        elif r.account_type == "EXPENSE":
            expenses = round_money(expenses + (dr - cr))
        elif r.code.startswith(("111", "112")):
            cash_bank = round_money(cash_bank + (dr - cr))
        elif r.code.startswith("131"):
            inv_val = round_money(inv_val + (dr - cr))

    net_profit = round_money(revenue - cogs - expenses)

    # AR & AP Aging buckets
    today = date.today()
    ar_invoices = (
        await db.execute(
            select(SalesInvoice).where(
                SalesInvoice.company_id == ctx.company_id,
                SalesInvoice.status.in_(["POSTED", "PARTIALLY_PAID"]),
            )
        )
    ).scalars().all()
    ap_bills = (
        await db.execute(
            select(PurSupplierBill).where(
                PurSupplierBill.company_id == ctx.company_id,
                PurSupplierBill.status.in_(["POSTED", "PARTIALLY_PAID"]),
            )
        )
    ).scalars().all()

    def _bucketize(docs):
        buckets = {"current": ZERO_MONEY, "days_1_30": ZERO_MONEY, "days_31_60": ZERO_MONEY, "days_61_90": ZERO_MONEY, "days_90_plus": ZERO_MONEY, "total": ZERO_MONEY}
        for d in docs:
            bal = round_money(d.balance_due_txn * d.fx_rate_to_base)
            days = (today - d.due_date).days
            if days <= 0:
                buckets["current"] = round_money(buckets["current"] + bal)
            elif days <= 30:
                buckets["days_1_30"] = round_money(buckets["days_1_30"] + bal)
            elif days <= 60:
                buckets["days_31_60"] = round_money(buckets["days_31_60"] + bal)
            elif days <= 90:
                buckets["days_61_90"] = round_money(buckets["days_61_90"] + bal)
            else:
                buckets["days_90_plus"] = round_money(buckets["days_90_plus"] + bal)
            buckets["total"] = round_money(buckets["total"] + bal)
        return {k: str(v) for k, v in buckets.items()}

    # Low stock items
    low_stock_rows = (
        await db.execute(
            select(MdmProduct.sku, MdmProduct.name_en, MdmProduct.reorder_point, InvStockBalance.qty_on_hand, InvStockBalance.qty_reserved)
            .join(InvStockBalance, InvStockBalance.product_id == MdmProduct.id)
            .where(
                MdmProduct.company_id == ctx.company_id,
                MdmProduct.reorder_point > 0,
                (InvStockBalance.qty_on_hand - InvStockBalance.qty_reserved) <= MdmProduct.reorder_point,
            )
            .limit(10)
        )
    ).all()

    pending_approvals = (
        await db.execute(
            select(func.count(AprInstance.id)).where(
                AprInstance.company_id == ctx.company_id, AprInstance.status == "PENDING_APPROVAL"
            )
        )
    ).scalar_one()

    # 12-Month Trend (FR-002)
    trend_rows = (
        await db.execute(
            select(
                extract("year", AccJournalEntry.posting_date).label("yr"),
                extract("month", AccJournalEntry.posting_date).label("mo"),
                AccAccount.account_type,
                func.coalesce(func.sum(AccJournalLine.debit_base), 0).label("dr"),
                func.coalesce(func.sum(AccJournalLine.credit_base), 0).label("cr"),
            )
            .join(AccJournalLine, AccJournalLine.journal_entry_id == AccJournalEntry.id)
            .join(AccAccount, AccAccount.id == AccJournalLine.account_id)
            .where(
                AccJournalEntry.company_id == ctx.company_id,
                AccJournalEntry.status == "POSTED",
                AccAccount.account_type.in_(["REVENUE", "COGS", "EXPENSE"]),
            )
            .group_by("yr", "mo", AccAccount.account_type)
            .order_by("yr", "mo")
        )
    ).all()

    monthly_map: dict[str, dict[str, Decimal]] = {}
    for tr in trend_rows:
        ym = f"{int(tr.yr)}-{int(tr.mo):02d}"
        if ym not in monthly_map:
            monthly_map[ym] = {"revenue": ZERO_MONEY, "cogs": ZERO_MONEY, "expenses": ZERO_MONEY}
        dr = Decimal(str(tr.dr))
        cr = Decimal(str(tr.cr))
        if tr.account_type == "REVENUE":
            monthly_map[ym]["revenue"] = round_money(monthly_map[ym]["revenue"] + (cr - dr))
        elif tr.account_type == "COGS":
            monthly_map[ym]["cogs"] = round_money(monthly_map[ym]["cogs"] + (dr - cr))
        elif tr.account_type == "EXPENSE":
            monthly_map[ym]["expenses"] = round_money(monthly_map[ym]["expenses"] + (dr - cr))

    monthly_trend = [
        {
            "month": ym,
            "revenue": float(vals["revenue"]),
            "cogs": float(vals["cogs"]),
            "expenses": float(vals["expenses"]),
            "net_profit": float(round_money(vals["revenue"] - vals["cogs"] - vals["expenses"])),
        }
        for ym, vals in sorted(monthly_map.items())
    ]

    payload = {
        "kpis": {
            "total_revenue": str(revenue),
            "total_cogs": str(cogs),
            "total_expenses": str(expenses),
            "net_profit": str(net_profit),
            "cash_and_bank": str(cash_bank),
            "inventory_valuation": str(inv_val),
            "pending_approvals": pending_approvals,
        },
        "monthly_trend": monthly_trend,
        "ar_aging": _bucketize(ar_invoices),
        "ap_aging": _bucketize(ap_bills),
        "low_stock_alerts": [
            {
                "sku": r.sku,
                "name_en": r.name_en,
                "available": str(r.qty_on_hand - r.qty_reserved),
                "reorder_point": str(r.reorder_point),
            }
            for r in low_stock_rows
        ],
    }
    await cache.set(cache_key, json.dumps(payload), ex=60)
    return payload


@router.get("/kpis")
async def dashboard_kpis(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """SRS API-M01-001: Executive KPI cards."""
    summary = await dashboard_summary(ctx=ctx, db=db)
    return summary["kpis"]


@router.get("/charts")
async def dashboard_charts(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """SRS API-M01-002: Monthly revenue/COGS/expense/net_profit chart & aging series."""
    summary = await dashboard_summary(ctx=ctx, db=db)
    return {
        "monthly_trend": summary["monthly_trend"],
        "ar_aging": summary["ar_aging"],
        "ap_aging": summary["ap_aging"],
    }


@router.get("/alerts")
async def dashboard_alerts(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """SRS API-M01-003: Operational low-stock and pending approval alerts."""
    summary = await dashboard_summary(ctx=ctx, db=db)
    return {
        "pending_approvals": summary["kpis"]["pending_approvals"],
        "low_stock_alerts": summary["low_stock_alerts"],
    }


@router.get("/drilldown")
async def dashboard_drilldown(
    metric: str = "revenue",
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """SRS API-M01-004: Metric drilldown rows for executive cards."""
    enforce_permission(ctx, "dashboard.view")
    summary = await dashboard_summary(ctx=ctx, db=db)
    return {"metric": metric, "monthly_trend": summary["monthly_trend"], "kpis": summary["kpis"]}
