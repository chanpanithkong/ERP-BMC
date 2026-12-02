"""SRS v1.0 Phase 2 Financial, Assets, HR, Workflow & Admin Endpoints."""

import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, round_fx, round_money
from app.core.deps import get_current_user
from app.core.exceptions import bad_request, conflict, not_found
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.accounting.engine import JournalLineInput, post_journal_entry
from app.modules.accounting.models import (
    AccAccount,
    AccBankAccount,
    AccFxRevaluationRun,
    ArCollectionActivity,
    ArCustomerRefund,
    CashClosing,
)
from app.modules.admin.models import (
    SysImportError,
    SysImportJob,
    SysIntegrationEndpoint,
)
from app.modules.admin.service import next_document_number, write_audit_log
from app.modules.approvals.models import AprDelegation, AprInstance, AprRule
from app.modules.docs_notify.models import DmsTemplate
from app.modules.fixed_assets.models import FamAsset, FamAssetMaintenance, FamAssetTransaction, FamDepreciationSchedule
from app.modules.hr.models import HrEmployee, HrEmploymentContract, HrHoliday, HrLeaveBalance, HrPerformanceReview, HrPosition
from app.modules.mdm.models import MdmProduct, MdmUom
from app.modules.payroll.models import PayStatutoryConfig
from app.modules.sales.models import SalesInvoice

fin_ext_router = APIRouter(tags=["SRS v1.0 Finance, Cash, Assets, HR & Admin Workflows"])
workflow_router = APIRouter(prefix="/workflow", tags=["M21 Approvals & Workflow"])
assets_router = APIRouter(prefix="/assets", tags=["M19 Fixed Assets"])


# ---------------------------------------------------------------------------
# M13 FX Revaluation (PR-28)
# ---------------------------------------------------------------------------
class FxRevalCreate(BaseModel):
    reval_date: date
    currency: str = "KHR"
    closing_rate: Decimal
    reference_gain_loss_base: Optional[Decimal] = None


@fin_ext_router.post("/accounting/fx-revaluation", status_code=201)
async def run_fx_revaluation(payload: FxRevalCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "accounting.post")
    closing = round_fx(payload.closing_rate)
    if closing <= Decimal("0"):
        raise bad_request("Closing rate must be positive")

    open_invs = (
        await db.execute(
            select(SalesInvoice).where(
                SalesInvoice.company_id == ctx.company_id,
                SalesInvoice.currency == payload.currency,
                SalesInvoice.status.in_(["POSTED", "PARTIALLY_PAID"]),
            )
        )
    ).scalars().all()
    gain_loss = ZERO_MONEY
    for inv in open_invs:
        old_base = round_money(inv.balance_due_txn * inv.fx_rate_to_base)
        new_base = round_money(inv.balance_due_txn * closing)
        gain_loss = round_money(gain_loss + (new_base - old_base))
    if payload.reference_gain_loss_base is not None:
        gain_loss = round_money(payload.reference_gain_loss_base)

    je_id = None
    if gain_loss != ZERO_MONEY:
        amt = abs(gain_loss)
        if gain_loss > ZERO_MONEY:
            lines = [JournalLineInput(account_code="1210", debit_base=amt), JournalLineInput(account_code="4820", credit_base=amt)]
        else:
            lines = [JournalLineInput(account_code="6820", debit_base=amt), JournalLineInput(account_code="1210", credit_base=amt)]
        je = await post_journal_entry(db, company_id=ctx.company_id, branch_id=ctx.active_branch_id, actor_id=ctx.user_id, posting_date=payload.reval_date, description=f"FX Revaluation {payload.currency} @ {closing}", lines=lines, source_type="FX_REVAL", source_id=uuid.uuid4())
        je_id = je.id

    run = AccFxRevaluationRun(company_id=ctx.company_id, reval_date=payload.reval_date, currency=payload.currency, closing_rate=closing, gain_loss_base=gain_loss, journal_entry_id=je_id, status="POSTED", created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(run)
    await db.commit()
    return {"id": str(run.id), "currency": run.currency, "closing_rate": str(closing), "gain_loss_base": str(gain_loss), "journal_entry_id": str(je_id) if je_id else None}


# ---------------------------------------------------------------------------
# M14 Receivables Refunds & Collection Activities
# ---------------------------------------------------------------------------
class CustomerRefundCreate(BaseModel):
    customer_id: uuid.UUID
    bank_account_id: uuid.UUID
    refund_date: date
    amount_base: Decimal


class CollectionActivityCreate(BaseModel):
    customer_id: uuid.UUID
    invoice_id: Optional[uuid.UUID] = None
    activity_date: date
    channel: str = "CALL"
    notes: str = ""


@fin_ext_router.get("/receivables/refunds")
async def ar_list_refunds(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "receivables.view")
    rows = (await db.execute(select(ArCustomerRefund).where(ArCustomerRefund.company_id == ctx.company_id).order_by(ArCustomerRefund.refund_date.desc()))).scalars().all()
    return [{"id": str(r.id), "doc_no": r.doc_no, "refund_date": r.refund_date.isoformat(), "amount_base": str(r.amount_base), "status": r.status} for r in rows]


@fin_ext_router.post("/receivables/refunds", status_code=201)
async def ar_create_refund(payload: CustomerRefundCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "receivables.post")
    bank = (await db.execute(select(AccBankAccount).where(AccBankAccount.id == payload.bank_account_id, AccBankAccount.company_id == ctx.company_id))).scalar_one_or_none()
    if not bank:
        raise not_found("Bank Account", payload.bank_account_id)
    gl_bank = (await db.execute(select(AccAccount).where(AccAccount.id == bank.gl_account_id))).scalar_one()
    amt = round_money(payload.amount_base)
    doc_no = await next_document_number(db, ctx.company_id, "CRFD", prefix="CRFD", year=payload.refund_date.year)
    ref = ArCustomerRefund(company_id=ctx.company_id, doc_no=doc_no, customer_id=payload.customer_id, bank_account_id=bank.id, refund_date=payload.refund_date, amount_base=amt, status="POSTED", created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(ref)
    await db.flush()
    await post_journal_entry(db, company_id=ctx.company_id, branch_id=ctx.active_branch_id, actor_id=ctx.user_id, posting_date=payload.refund_date, description=f"Customer Refund {doc_no}", lines=[JournalLineInput(account_code="2140", debit_base=amt, partner_type="CUSTOMER", partner_id=payload.customer_id), JournalLineInput(account_code=gl_bank.code, credit_base=amt)], source_type="CUSTOMER_REFUND", source_id=ref.id)
    await db.commit()
    return {"id": str(ref.id), "doc_no": ref.doc_no, "amount_base": str(ref.amount_base)}


@fin_ext_router.get("/receivables/collections")
async def ar_list_collections(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "receivables.view")
    rows = (await db.execute(select(ArCollectionActivity).where(ArCollectionActivity.company_id == ctx.company_id).order_by(ArCollectionActivity.activity_date.desc()))).scalars().all()
    return [{"id": str(c.id), "customer_id": str(c.customer_id), "activity_date": c.activity_date.isoformat(), "channel": c.channel, "notes": c.notes} for c in rows]


@fin_ext_router.post("/receivables/collections", status_code=201)
async def ar_create_collection(payload: CollectionActivityCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "receivables.create")
    c = ArCollectionActivity(company_id=ctx.company_id, customer_id=payload.customer_id, invoice_id=payload.invoice_id, activity_date=payload.activity_date, channel=payload.channel, notes=payload.notes, created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(c)
    await db.commit()
    return {"id": str(c.id), "channel": c.channel}


# ---------------------------------------------------------------------------
# M16 Cash Transfers & Daily Closings (PR-08)
# ---------------------------------------------------------------------------
class CashTransferCreate(BaseModel):
    from_bank_account_id: uuid.UUID
    to_bank_account_id: uuid.UUID
    transfer_date: date
    amount_base: Decimal
    notes: str = ""


class CashClosingCreate(BaseModel):
    bank_account_id: uuid.UUID
    closing_date: date
    expected_balance_base: Decimal
    counted_balance_base: Decimal


@fin_ext_router.post("/cash/transfers", status_code=201)
async def cash_inter_account_transfer(payload: CashTransferCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "cash.post")
    if payload.from_bank_account_id == payload.to_bank_account_id:
        raise bad_request("Source and destination accounts must differ")
    src = (await db.execute(select(AccBankAccount).where(AccBankAccount.id == payload.from_bank_account_id, AccBankAccount.company_id == ctx.company_id))).scalar_one_or_none()
    dst = (await db.execute(select(AccBankAccount).where(AccBankAccount.id == payload.to_bank_account_id, AccBankAccount.company_id == ctx.company_id))).scalar_one_or_none()
    if not src or not dst:
        raise not_found("Bank Account")
    src_gl = (await db.execute(select(AccAccount).where(AccAccount.id == src.gl_account_id))).scalar_one()
    dst_gl = (await db.execute(select(AccAccount).where(AccAccount.id == dst.gl_account_id))).scalar_one()
    amt = round_money(payload.amount_base)
    je = await post_journal_entry(db, company_id=ctx.company_id, branch_id=ctx.active_branch_id, actor_id=ctx.user_id, posting_date=payload.transfer_date, description=f"Cash Transfer {src.code} -> {dst.code} {payload.notes}", lines=[JournalLineInput(account_code=dst_gl.code, debit_base=amt), JournalLineInput(account_code=src_gl.code, credit_base=amt)], source_type="CASH_TRANSFER", source_id=uuid.uuid4())
    await db.commit()
    return {"journal_entry_id": str(je.id), "je_no": je.je_no, "amount_base": str(amt)}


@fin_ext_router.post("/cash/closings", status_code=201)
async def cash_create_closing(payload: CashClosingCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """SRS PR-08: Daily cash closing with automated Cash Over/Short GL posting."""
    enforce_permission(ctx, "cash.post")
    bank = (await db.execute(select(AccBankAccount).where(AccBankAccount.id == payload.bank_account_id, AccBankAccount.company_id == ctx.company_id))).scalar_one_or_none()
    if not bank:
        raise not_found("Bank Account", payload.bank_account_id)
    exp = round_money(payload.expected_balance_base)
    cnt = round_money(payload.counted_balance_base)
    var = round_money(cnt - exp)
    cc = CashClosing(company_id=ctx.company_id, bank_account_id=bank.id, closing_date=payload.closing_date, expected_balance_base=exp, counted_balance_base=cnt, variance_base=var, status="CLOSED", created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(cc)
    await db.flush()
    if var != ZERO_MONEY:
        bank_gl = (await db.execute(select(AccAccount).where(AccAccount.id == bank.gl_account_id))).scalar_one()
        diff = abs(var)
        lines = [JournalLineInput(account_code=bank_gl.code, debit_base=diff), JournalLineInput(account_code="6900", credit_base=diff)] if var > ZERO_MONEY else [JournalLineInput(account_code="6900", debit_base=diff), JournalLineInput(account_code=bank_gl.code, credit_base=diff)]
        await post_journal_entry(db, company_id=ctx.company_id, branch_id=ctx.active_branch_id, actor_id=ctx.user_id, posting_date=payload.closing_date, description=f"Cash Over/Short {bank.code}", lines=lines, source_type="CASH_CLOSING", source_id=cc.id)
    await db.commit()
    return {"id": str(cc.id), "variance_base": str(var), "status": cc.status}


# ---------------------------------------------------------------------------
# M19 Fixed Assets Register, Maintenance & Disposal (PR-26)
# ---------------------------------------------------------------------------
class AssetMaintenanceCreate(BaseModel):
    maintenance_date: date
    description: str
    cost_base: Decimal = Decimal("0.0000")


class AssetDisposeReq(BaseModel):
    disposal_date: date
    proceeds_base: Decimal = Decimal("0.0000")


@assets_router.get("")
async def assets_list(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "fixed_assets.view")
    rows = (await db.execute(select(FamAsset).where(FamAsset.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(a.id), "asset_code": a.asset_code, "name_en": a.name_en, "name_km": a.name_km, "category": a.category, "acquisition_cost_base": str(a.acquisition_cost_base), "accumulated_depr_base": str(a.accumulated_depr_base), "net_book_value_base": str(round_money(a.acquisition_cost_base - a.accumulated_depr_base)), "status": a.status} for a in rows]


@assets_router.get("/depreciation-schedules")
async def assets_schedules(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "fixed_assets.view")
    rows = (await db.execute(select(FamDepreciationSchedule).where(FamDepreciationSchedule.company_id == ctx.company_id).order_by(FamDepreciationSchedule.period_date.desc()).limit(200))).scalars().all()
    return [{"id": str(s.id), "asset_id": str(s.asset_id), "period_date": s.period_date.isoformat(), "depreciation_base": str(s.depreciation_base), "net_book_value_base": str(s.net_book_value_base), "is_posted": s.is_posted} for s in rows]


@assets_router.get("/maintenance")
async def assets_maintenance(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "fixed_assets.view")
    rows = (await db.execute(select(FamAssetMaintenance).where(FamAssetMaintenance.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(m.id), "asset_id": str(m.asset_id), "maintenance_date": m.maintenance_date.isoformat(), "description": m.description, "cost_base": str(m.cost_base)} for m in rows]


@assets_router.post("/{asset_id}/maintenance", status_code=201)
async def assets_add_maintenance(asset_id: uuid.UUID, payload: AssetMaintenanceCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "fixed_assets.create")
    m = FamAssetMaintenance(company_id=ctx.company_id, asset_id=asset_id, maintenance_date=payload.maintenance_date, description=payload.description, cost_base=round_money(payload.cost_base), created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(m)
    await db.commit()
    return {"id": str(m.id), "cost_base": str(m.cost_base)}


@assets_router.post("/{asset_id}/dispose")
async def assets_dispose(asset_id: uuid.UUID, payload: AssetDisposeReq, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """SRS PR-26: Fixed asset disposal posting proceeds, accum depreciation removal & gain/loss."""
    enforce_permission(ctx, "fixed_assets.post")
    asset = (await db.execute(select(FamAsset).where(FamAsset.id == asset_id, FamAsset.company_id == ctx.company_id))).scalar_one_or_none()
    if not asset:
        raise not_found("Fixed Asset", asset_id)
    if asset.status == "DISPOSED":
        raise conflict("Asset already disposed")
    proceeds = round_money(payload.proceeds_base)
    cost = round_money(asset.acquisition_cost_base)
    accum = round_money(asset.accumulated_depr_base)
    nbv = round_money(cost - accum)
    gain_loss = round_money(proceeds - nbv)

    je_lines: list[JournalLineInput] = []
    if proceeds > ZERO_MONEY:
        je_lines.append(JournalLineInput(account_code="1120", debit_base=proceeds))
    if accum > ZERO_MONEY:
        je_lines.append(JournalLineInput(account_code="1590", debit_base=accum))
    je_lines.append(JournalLineInput(account_code="1520", credit_base=cost))
    if gain_loss > ZERO_MONEY:
        je_lines.append(JournalLineInput(account_code="4810", credit_base=gain_loss))
    elif gain_loss < ZERO_MONEY:
        je_lines.append(JournalLineInput(account_code="6210", debit_base=abs(gain_loss)))

    je = await post_journal_entry(db, company_id=ctx.company_id, branch_id=ctx.active_branch_id, actor_id=ctx.user_id, posting_date=payload.disposal_date, description=f"Asset Disposal {asset.asset_code}", lines=je_lines, source_type="FA_DISPOSAL", source_id=asset.id)
    asset.status = "DISPOSED"
    db.add(FamAssetTransaction(company_id=ctx.company_id, asset_id=asset.id, txn_type="DISPOSE", txn_date=payload.disposal_date, amount_base=proceeds, journal_entry_id=je.id, created_by=ctx.user_id, updated_by=ctx.user_id))
    await db.commit()
    return {"id": str(asset.id), "status": "DISPOSED", "gain_loss_base": str(gain_loss), "journal_entry_id": str(je.id)}


# ---------------------------------------------------------------------------
# M17 HR Extended, M18 Statutory, M21 Workflow & M23/24 Admin
# ---------------------------------------------------------------------------
class PositionCreate(BaseModel):
    code: str
    title_en: str
    title_km: str = ""
    department_id: Optional[uuid.UUID] = None


class ContractCreate(BaseModel):
    employee_id: uuid.UUID
    contract_type: str = "UDC"
    start_date: date
    end_date: Optional[date] = None
    base_salary_base: Decimal


class HolidayCreate(BaseModel):
    holiday_date: date
    name_en: str
    name_km: str = ""


class LeaveBalanceCreate(BaseModel):
    employee_id: uuid.UUID
    leave_type: str = "ANNUAL"
    leave_year: int = 2026
    entitled_days: Decimal = Decimal("18.0000")
    used_days: Decimal = Decimal("0.0000")


class PerformanceReviewCreate(BaseModel):
    employee_id: uuid.UUID
    review_period: str
    rating: Decimal = Decimal("4.0000")
    comments: str = ""


class DelegationCreate(BaseModel):
    delegate_user_id: uuid.UUID
    start_date: date
    end_date: date


class DocTemplateCreate(BaseModel):
    code: str
    name_en: str
    name_km: str = ""
    html_template: str
    is_default: bool = False


class ProductImportItem(BaseModel):
    sku: str
    name_en: str
    name_km: str = ""
    sales_price: Decimal = Decimal("10.0000")


class ProductImportBatch(BaseModel):
    file_name: str = "products_import.json"
    items: list[ProductImportItem]


class IntegrationCreate(BaseModel):
    name: str
    provider: str
    endpoint_url: str


@fin_ext_router.get("/hr/positions")
async def hr_positions(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "hr.view")
    rows = (await db.execute(select(HrPosition).where(HrPosition.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(p.id), "code": p.code, "title_en": p.title_en, "title_km": p.title_km} for p in rows]


@fin_ext_router.post("/hr/positions", status_code=201)
async def hr_create_position(payload: PositionCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "hr.create")
    p = HrPosition(company_id=ctx.company_id, created_by=ctx.user_id, updated_by=ctx.user_id, **payload.model_dump())
    db.add(p)
    await db.commit()
    return {"id": str(p.id), "code": p.code}


@fin_ext_router.get("/hr/contracts")
async def hr_contracts(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "hr.view")
    rows = (await db.execute(select(HrEmploymentContract).where(HrEmploymentContract.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(c.id), "employee_id": str(c.employee_id), "contract_type": c.contract_type, "start_date": c.start_date.isoformat(), "status": c.status} for c in rows]


@fin_ext_router.post("/hr/contracts", status_code=201)
async def hr_create_contract(payload: ContractCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "hr.create")
    c = HrEmploymentContract(company_id=ctx.company_id, created_by=ctx.user_id, updated_by=ctx.user_id, **payload.model_dump())
    db.add(c)
    await db.commit()
    return {"id": str(c.id), "contract_type": c.contract_type}


@fin_ext_router.get("/hr/holidays")
async def hr_holidays(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "hr.view")
    rows = (await db.execute(select(HrHoliday).where(HrHoliday.company_id == ctx.company_id).order_by(HrHoliday.holiday_date.asc()))).scalars().all()
    return [{"id": str(h.id), "holiday_date": h.holiday_date.isoformat(), "name_en": h.name_en, "name_km": h.name_km} for h in rows]


@fin_ext_router.post("/hr/holidays", status_code=201)
async def hr_create_holiday(payload: HolidayCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "hr.create")
    h = HrHoliday(company_id=ctx.company_id, holiday_date=payload.holiday_date, name_en=payload.name_en, name_km=payload.name_km, created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(h)
    await db.commit()
    return {"id": str(h.id), "name_en": h.name_en}


@fin_ext_router.get("/hr/leave-balances")
async def hr_leave_balances(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "hr.view")
    rows = (await db.execute(select(HrLeaveBalance).where(HrLeaveBalance.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(b.id), "employee_id": str(b.employee_id), "leave_type": b.leave_type, "leave_year": b.leave_year, "entitled_days": str(b.entitled_days), "used_days": str(b.used_days)} for b in rows]


@fin_ext_router.post("/hr/leave-balances", status_code=201)
async def hr_create_leave_balance(payload: LeaveBalanceCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "hr.create")
    b = HrLeaveBalance(company_id=ctx.company_id, created_by=ctx.user_id, updated_by=ctx.user_id, **payload.model_dump())
    db.add(b)
    await db.commit()
    return {"id": str(b.id)}


@fin_ext_router.get("/hr/performance")
async def hr_performance(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "hr.view")
    rows = (await db.execute(select(HrPerformanceReview).where(HrPerformanceReview.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(r.id), "employee_id": str(r.employee_id), "review_period": r.review_period, "rating": str(r.rating), "comments": r.comments} for r in rows]


@fin_ext_router.post("/hr/performance", status_code=201)
async def hr_create_performance(payload: PerformanceReviewCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "hr.create")
    r = HrPerformanceReview(company_id=ctx.company_id, created_by=ctx.user_id, updated_by=ctx.user_id, **payload.model_dump())
    db.add(r)
    await db.commit()
    return {"id": str(r.id), "rating": str(r.rating)}


@fin_ext_router.get("/payroll/statutory")
async def payroll_statutory(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "payroll.view")
    rows = (await db.execute(select(PayStatutoryConfig).where(PayStatutoryConfig.company_id == ctx.company_id).order_by(PayStatutoryConfig.effective_from.desc()))).scalars().all()
    return [
        {
            "id": str(s.id),
            "config_name": s.config_name,
            "effective_from": s.effective_from.isoformat(),
            "nssf_wage_floor_khr": str(s.nssf_wage_floor_khr),
            "nssf_wage_ceiling_khr": str(s.nssf_wage_ceiling_khr),
            "nssf_occ_risk_er_pct": str(s.nssf_occ_risk_er_pct),
            "nssf_health_er_pct": str(s.nssf_health_er_pct),
            "nssf_pension_er_pct": str(s.nssf_pension_er_pct),
            "nssf_pension_ee_pct": str(s.nssf_pension_ee_pct),
            "tos_dependent_relief_khr": str(s.tos_dependent_relief_khr),
            "tos_brackets_khr": s.tos_brackets_khr,
        }
        for s in rows
    ]


@fin_ext_router.get("/documents/templates")
async def doc_templates(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "docs.view")
    rows = (await db.execute(select(DmsTemplate).where(DmsTemplate.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(t.id), "code": t.code, "name_en": t.name_en, "name_km": t.name_km, "is_default": t.is_default} for t in rows]


@fin_ext_router.post("/documents/templates", status_code=201)
async def create_doc_template(payload: DocTemplateCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "system.manage")
    dt = DmsTemplate(company_id=ctx.company_id, created_by=ctx.user_id, updated_by=ctx.user_id, **payload.model_dump())
    db.add(dt)
    await db.commit()
    return {"id": str(dt.id), "code": dt.code}


@fin_ext_router.post("/admin/imports/products", status_code=201)
async def import_products_job(payload: ProductImportBatch, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "mdm.create")
    uom = (await db.execute(select(MdmUom).where(MdmUom.company_id == ctx.company_id).limit(1))).scalar_one()
    job = SysImportJob(company_id=ctx.company_id, entity_type="PRODUCTS", file_name=payload.file_name, status="COMPLETED", total_rows=len(payload.items), created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(job)
    await db.flush()
    ok_cnt = 0
    err_cnt = 0
    for idx, item in enumerate(payload.items, start=1):
        exists = (await db.execute(select(MdmProduct).where(MdmProduct.company_id == ctx.company_id, MdmProduct.sku == item.sku))).scalar_one_or_none()
        if exists:
            err_cnt += 1
            db.add(SysImportError(company_id=ctx.company_id, import_job_id=job.id, row_number=idx, error_code="DUPLICATE_SKU", error_message=f"SKU {item.sku} already exists", raw_row={"sku": item.sku}, created_by=ctx.user_id, updated_by=ctx.user_id))
            continue
        db.add(MdmProduct(company_id=ctx.company_id, sku=item.sku, name_en=item.name_en, name_km=item.name_km, base_uom_id=uom.id, sales_price=round_money(item.sales_price), created_by=ctx.user_id, updated_by=ctx.user_id))
        ok_cnt += 1
    job.success_rows = ok_cnt
    job.error_rows = err_cnt
    await db.commit()
    return {"id": str(job.id), "total_rows": job.total_rows, "success_rows": ok_cnt, "error_rows": err_cnt}


@fin_ext_router.post("/admin/integrations", status_code=201)
async def create_integration(payload: IntegrationCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "system.manage")
    ep = SysIntegrationEndpoint(company_id=ctx.company_id, created_by=ctx.user_id, updated_by=ctx.user_id, **payload.model_dump())
    db.add(ep)
    await db.commit()
    return {"id": str(ep.id), "name": ep.name, "provider": ep.provider}


@workflow_router.get("/instances")
async def wf_instances(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "approvals.view")
    rows = (await db.execute(select(AprInstance).where(AprInstance.company_id == ctx.company_id).order_by(AprInstance.created_at.desc()).limit(100))).scalars().all()
    return [{"id": str(a.id), "document_type": a.document_type, "document_no": a.document_no, "amount_base": str(a.amount_base), "required_role_code": a.required_role_code, "status": a.status} for a in rows]


@workflow_router.get("/rules")
async def wf_rules(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "approvals.view")
    rows = (await db.execute(select(AprRule).where(AprRule.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(r.id), "document_type": r.document_type, "step_order": r.step_order, "min_amount_base": str(r.min_amount_base), "approver_role_code": r.approver_role_code, "is_active": r.is_active} for r in rows]


@workflow_router.get("/delegations")
async def wf_delegations(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "approvals.view")
    rows = (await db.execute(select(AprDelegation).where(AprDelegation.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(d.id), "delegator_user_id": str(d.delegator_user_id), "delegate_user_id": str(d.delegate_user_id), "start_date": d.start_date.isoformat(), "end_date": d.end_date.isoformat(), "is_active": d.is_active} for d in rows]


@workflow_router.post("/delegations", status_code=201)
async def wf_create_delegation(payload: DelegationCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "approvals.view")
    d = AprDelegation(company_id=ctx.company_id, delegator_user_id=ctx.user_id, delegate_user_id=payload.delegate_user_id, start_date=payload.start_date, end_date=payload.end_date, created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(d)
    await db.commit()
    return {"id": str(d.id), "status": "ACTIVE"}
