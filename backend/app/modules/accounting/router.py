import uuid
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, round_fx, round_money
from app.core.deps import get_current_user
from app.core.exceptions import bad_request, not_found
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.admin.service import check_idempotency, save_idempotency
from app.modules.accounting.engine import (
    JournalLineInput,
    post_journal_entry,
    record_ar_ap_payment,
    reverse_journal_entry,
)
from app.modules.accounting.models import (
    AccAccount,
    AccBankAccount,
    AccBankReconciliation,
    AccBankStatementLine,
    AccFxRevaluationRun,
    AccJournalEntry,
    AccJournalLine,
    AccPayment,
    AccTaxLedgerEntry,
    ArCollectionActivity,
    ArCustomerRefund,
    CashClosing,
)
from app.modules.purchasing.models import PurSupplierBill
from app.modules.sales.models import SalesInvoice

router = APIRouter(prefix="/accounting", tags=["M13 Accounting & GL"])
receivables_router = APIRouter(prefix="/receivables", tags=["M14 Accounts Receivable"])
payables_router = APIRouter(prefix="/payables", tags=["M15 Accounts Payable"])
cash_router = APIRouter(prefix="/cash", tags=["M16 Cash & Banking"])


class AccountCreate(BaseModel):
    code: str
    name_en: str
    name_km: str = ""
    account_type: str
    normal_balance: str = "DEBIT"
    currency: str = "USD"


class JournalLineReq(BaseModel):
    account_code: str
    debit_base: Decimal = Decimal("0.0000")
    credit_base: Decimal = Decimal("0.0000")
    description: str = ""


class JournalPostRequest(BaseModel):
    posting_date: date
    description: str
    currency: str = "USD"
    fx_rate_to_base: Decimal = Decimal("1.00000000")
    lines: list[JournalLineReq]


class JournalReverseRequest(BaseModel):
    reversal_date: date
    reason: str


class PaymentAllocationReq(BaseModel):
    target_id: uuid.UUID
    allocated_txn: Decimal


class PaymentCreateRequest(BaseModel):
    payment_type: str  # RECEIPT or VENDOR_PAYMENT
    partner_type: str  # CUSTOMER or SUPPLIER
    partner_id: uuid.UUID
    bank_account_id: uuid.UUID
    payment_date: date
    currency: str = "USD"
    fx_rate_to_base: Decimal = Decimal("1.00000000")
    amount_txn: Decimal
    reference_no: Optional[str] = None
    allocations: list[PaymentAllocationReq] = []


class BankAccountCreate(BaseModel):
    code: str
    name_en: str
    name_km: str = ""
    account_kind: str = "BANK"
    currency: str = "USD"
    gl_account_id: uuid.UUID


class BankReconCreate(BaseModel):
    bank_account_id: uuid.UUID
    statement_date: date
    statement_ending_balance: Decimal


@router.get("/accounts")
async def list_coa(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "accounting.view")
    res = await db.execute(
        select(AccAccount).where(AccAccount.company_id == ctx.company_id).order_by(AccAccount.code.asc())
    )
    return [
        {
            "id": str(a.id),
            "code": a.code,
            "name_en": a.name_en,
            "name_km": a.name_km,
            "account_type": a.account_type,
            "normal_balance": a.normal_balance,
            "currency": a.currency,
            "is_control_account": a.is_control_account,
        }
        for a in res.scalars().all()
    ]


@router.post("/accounts", status_code=201)
async def create_account(
    payload: AccountCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "accounting.create")
    acct = AccAccount(
        company_id=ctx.company_id,
        code=payload.code,
        name_en=payload.name_en,
        name_km=payload.name_km,
        account_type=payload.account_type,
        normal_balance=payload.normal_balance,
        currency=payload.currency,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(acct)
    await db.commit()
    return {"id": str(acct.id), "code": acct.code}


@router.get("/journals")
async def list_journals(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "accounting.view")
    res = await db.execute(
        select(AccJournalEntry)
        .where(AccJournalEntry.company_id == ctx.company_id)
        .order_by(AccJournalEntry.posting_date.desc(), AccJournalEntry.je_no.desc())
    )
    return [
        {
            "id": str(j.id),
            "je_no": j.je_no,
            "posting_date": j.posting_date.isoformat(),
            "source_type": j.source_type,
            "description": j.description,
            "total_debit_base": str(j.total_debit_base),
            "total_credit_base": str(j.total_credit_base),
            "status": j.status,
        }
        for j in res.scalars().all()
    ]


@router.post("/journals/post", status_code=201)
async def create_and_post_journal(
    payload: JournalPostRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "accounting.post")
    req_dump = payload.model_dump(mode="json")
    cached = await check_idempotency(
        db, ctx.company_id, idempotency_key, "/accounting/journals/post", request_payload=req_dump
    )
    if cached:
        return cached
    je = await post_journal_entry(
        db,
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        actor_id=ctx.user_id,
        posting_date=payload.posting_date,
        description=payload.description,
        currency=payload.currency,
        fx_rate_to_base=round_fx(payload.fx_rate_to_base),
        lines=[
            JournalLineInput(
                account_code=ln.account_code,
                debit_base=ln.debit_base,
                credit_base=ln.credit_base,
                description=ln.description,
            )
            for ln in payload.lines
        ],
    )
    resp_body = {
        "id": str(je.id),
        "je_no": je.je_no,
        "status": je.status,
        "total_debit_base": str(je.total_debit_base),
        "total_credit_base": str(je.total_credit_base),
    }
    await save_idempotency(
        db, ctx.company_id, idempotency_key, "/accounting/journals/post", 201, resp_body, request_payload=req_dump
    )
    await db.commit()
    return resp_body


@router.post("/journals/{journal_id}/reverse")
async def reverse_journal(
    journal_id: uuid.UUID,
    payload: JournalReverseRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "accounting.reverse")
    rev = await reverse_journal_entry(
        db,
        company_id=ctx.company_id,
        actor_id=ctx.user_id,
        journal_entry_id=journal_id,
        reversal_date=payload.reversal_date,
        reason=payload.reason,
    )
    await db.commit()
    return {"id": str(rev.id), "je_no": rev.je_no, "status": rev.status}


@router.get("/bank-accounts")
async def list_bank_accounts(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "banking.view")
    res = await db.execute(select(AccBankAccount).where(AccBankAccount.company_id == ctx.company_id))
    return [
        {
            "id": str(b.id),
            "code": b.code,
            "name_en": b.name_en,
            "account_kind": b.account_kind,
            "currency": b.currency,
            "gl_account_id": str(b.gl_account_id),
        }
        for b in res.scalars().all()
    ]


@router.post("/bank-accounts", status_code=201)
async def create_bank_account(
    payload: BankAccountCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "banking.create")
    bank = AccBankAccount(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        code=payload.code,
        name_en=payload.name_en,
        name_km=payload.name_km,
        account_kind=payload.account_kind,
        currency=payload.currency,
        gl_account_id=payload.gl_account_id,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(bank)
    await db.commit()
    return {"id": str(bank.id), "code": bank.code}


@router.post("/payments", status_code=201)
async def create_payment(
    payload: PaymentCreateRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "accounting.post")
    req_dump = payload.model_dump(mode="json")
    cached = await check_idempotency(
        db, ctx.company_id, idempotency_key, "/accounting/payments", request_payload=req_dump
    )
    if cached:
        return cached
    pay = await record_ar_ap_payment(
        db,
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        actor_id=ctx.user_id,
        payment_type=payload.payment_type,
        partner_type=payload.partner_type,
        partner_id=payload.partner_id,
        bank_account_id=payload.bank_account_id,
        payment_date=payload.payment_date,
        currency=payload.currency,
        fx_rate_to_base=payload.fx_rate_to_base,
        amount_txn=payload.amount_txn,
        allocations=[{"target_id": a.target_id, "allocated_txn": a.allocated_txn} for a in payload.allocations],
        reference_no=payload.reference_no,
    )
    resp_body = {
        "id": str(pay.id),
        "doc_no": pay.doc_no,
        "amount_base": str(pay.amount_base),
        "journal_entry_id": str(pay.journal_entry_id),
    }
    await save_idempotency(
        db, ctx.company_id, idempotency_key, "/accounting/payments", 201, resp_body, request_payload=req_dump
    )
    await db.commit()
    return resp_body


@router.post("/bank-reconciliations", status_code=201)
async def create_bank_reconciliation(
    payload: BankReconCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "banking.create")
    bank = (
        await db.execute(select(AccBankAccount).where(AccBankAccount.id == payload.bank_account_id, AccBankAccount.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not bank:
        raise not_found("Bank Account", payload.bank_account_id)

    line_sums = (
        await db.execute(
            select(
                func.coalesce(func.sum(AccJournalLine.debit_base), 0),
                func.coalesce(func.sum(AccJournalLine.credit_base), 0),
            )
            .join(AccJournalEntry, AccJournalEntry.id == AccJournalLine.journal_entry_id)
            .where(
                AccJournalEntry.company_id == ctx.company_id,
                AccJournalEntry.status == "POSTED",
                AccJournalEntry.posting_date <= payload.statement_date,
                AccJournalLine.account_id == bank.gl_account_id,
            )
        )
    ).one()
    book_bal = round_money(Decimal(str(line_sums[0])) - Decimal(str(line_sums[1])))

    recon = AccBankReconciliation(
        company_id=ctx.company_id,
        bank_account_id=bank.id,
        statement_date=payload.statement_date,
        statement_ending_balance=round_money(payload.statement_ending_balance),
        book_balance=book_bal,
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(recon)
    await db.commit()
    return {"id": str(recon.id), "book_balance": str(book_bal), "statement_ending_balance": str(recon.statement_ending_balance)}


@router.post("/bank-reconciliations/{recon_id}/finalize")
async def finalize_bank_reconciliation(
    recon_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "banking.post")
    recon = (
        await db.execute(select(AccBankReconciliation).where(AccBankReconciliation.id == recon_id, AccBankReconciliation.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not recon:
        raise not_found("Bank Reconciliation", recon_id)
    recon.status = "FINALIZED"
    await db.commit()
    return {"id": str(recon.id), "status": recon.status}


@router.get("/statements/trial-balance")
async def trial_balance(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "accounting.view")
    stmt = (
        select(
            AccAccount.code,
            AccAccount.name_en,
            AccAccount.name_km,
            AccAccount.account_type,
            func.coalesce(func.sum(AccJournalLine.debit_base), 0).label("debit"),
            func.coalesce(func.sum(AccJournalLine.credit_base), 0).label("credit"),
        )
        .outerjoin(AccJournalLine, AccJournalLine.account_id == AccAccount.id)
        .outerjoin(
            AccJournalEntry,
            (AccJournalEntry.id == AccJournalLine.journal_entry_id) & (AccJournalEntry.status == "POSTED"),
        )
        .where(AccAccount.company_id == ctx.company_id)
        .group_by(AccAccount.id, AccAccount.code, AccAccount.name_en, AccAccount.name_km, AccAccount.account_type)
        .order_by(AccAccount.code.asc())
    )
    rows = (await db.execute(stmt)).all()
    items = []
    tot_dr = ZERO_MONEY
    tot_cr = ZERO_MONEY
    for r in rows:
        dr = round_money(Decimal(str(r.debit)))
        cr = round_money(Decimal(str(r.credit)))
        if dr == ZERO_MONEY and cr == ZERO_MONEY:
            continue
        tot_dr = round_money(tot_dr + dr)
        tot_cr = round_money(tot_cr + cr)
        items.append(
            {
                "code": r.code,
                "name_en": r.name_en,
                "name_km": r.name_km,
                "account_type": r.account_type,
                "debit": str(dr),
                "credit": str(cr),
                "net_balance": str(round_money(dr - cr)),
            }
        )
    return {
        "rows": items,
        "total_debit": str(tot_dr),
        "total_credit": str(tot_cr),
        "balanced": tot_dr == tot_cr,
    }


@router.get("/statements/profit-and-loss")
async def profit_and_loss(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    tb = await trial_balance(ctx=ctx, db=db)
    revenue = ZERO_MONEY
    cogs = ZERO_MONEY
    expenses = ZERO_MONEY
    for row in tb["rows"]:
        dr = Decimal(row["debit"])
        cr = Decimal(row["credit"])
        if row["account_type"] == "REVENUE":
            revenue = round_money(revenue + (cr - dr))
        elif row["account_type"] == "COGS":
            cogs = round_money(cogs + (dr - cr))
        elif row["account_type"] == "EXPENSE":
            expenses = round_money(expenses + (dr - cr))
    gross_profit = round_money(revenue - cogs)
    net_income = round_money(gross_profit - expenses)
    return {
        "revenue": str(revenue),
        "cogs": str(cogs),
        "gross_profit": str(gross_profit),
        "operating_expenses": str(expenses),
        "net_income": str(net_income),
    }


@router.get("/statements/balance-sheet")
async def balance_sheet(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    tb = await trial_balance(ctx=ctx, db=db)
    assets = ZERO_MONEY
    liabilities = ZERO_MONEY
    equity = ZERO_MONEY
    pl_net = ZERO_MONEY
    for row in tb["rows"]:
        dr = Decimal(row["debit"])
        cr = Decimal(row["credit"])
        t = row["account_type"]
        if t == "ASSET":
            assets = round_money(assets + (dr - cr))
        elif t == "LIABILITY":
            liabilities = round_money(liabilities + (cr - dr))
        elif t == "EQUITY":
            equity = round_money(equity + (cr - dr))
        elif t == "REVENUE":
            pl_net = round_money(pl_net + (cr - dr))
        elif t in ("COGS", "EXPENSE"):
            pl_net = round_money(pl_net - (dr - cr))
    total_equity = round_money(equity + pl_net)
    return {
        "total_assets": str(assets),
        "total_liabilities": str(liabilities),
        "total_equity": str(total_equity),
        "current_year_earnings": str(pl_net),
        "balanced": assets == round_money(liabilities + total_equity),
    }


@router.get("/accounts/{account_id}/ledger")
async def account_ledger_drilldown(
    account_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """FR-117: Interactive account ledger drill-down with running balance."""
    enforce_permission(ctx, "accounting.view")
    acct = (
        await db.execute(select(AccAccount).where(AccAccount.id == account_id, AccAccount.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not acct:
        raise not_found("GL Account", account_id)

    rows = (
        await db.execute(
            select(
                AccJournalEntry.je_no,
                AccJournalEntry.posting_date,
                AccJournalEntry.source_type,
                AccJournalLine.description,
                AccJournalLine.debit_base,
                AccJournalLine.credit_base,
            )
            .join(AccJournalEntry, AccJournalEntry.id == AccJournalLine.journal_entry_id)
            .where(
                AccJournalEntry.company_id == ctx.company_id,
                AccJournalEntry.status == "POSTED",
                AccJournalLine.account_id == account_id,
            )
            .order_by(AccJournalEntry.posting_date.asc(), AccJournalEntry.je_no.asc())
        )
    ).all()

    running = ZERO_MONEY
    entries = []
    for r in rows:
        delta = round_money(r.debit_base - r.credit_base) if acct.normal_balance == "DEBIT" else round_money(r.credit_base - r.debit_base)
        running = round_money(running + delta)
        entries.append(
            {
                "je_no": r.je_no,
                "posting_date": r.posting_date.isoformat(),
                "source_type": r.source_type,
                "description": r.description,
                "debit_base": str(r.debit_base),
                "credit_base": str(r.credit_base),
                "running_balance": str(running),
            }
        )
    return {"account_code": acct.code, "account_name": acct.name_en, "entries": entries, "ending_balance": str(running)}


@router.get("/statements/cash-flow")
async def cash_flow_statement(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """FR-116: Direct Cash Flow Statement from posted cash/bank account movements."""
    enforce_permission(ctx, "accounting.view")
    cash_rows = (
        await db.execute(
            select(
                AccJournalEntry.source_type,
                func.coalesce(func.sum(AccJournalLine.debit_base), 0).label("inflow"),
                func.coalesce(func.sum(AccJournalLine.credit_base), 0).label("outflow"),
            )
            .join(AccJournalEntry, AccJournalEntry.id == AccJournalLine.journal_entry_id)
            .join(AccAccount, AccAccount.id == AccJournalLine.account_id)
            .where(
                AccJournalEntry.company_id == ctx.company_id,
                AccJournalEntry.status == "POSTED",
                AccAccount.control_subledger == "CASH",
            )
            .group_by(AccJournalEntry.source_type)
        )
    ).all()

    total_inflow = ZERO_MONEY
    total_outflow = ZERO_MONEY
    breakdown = []
    for r in cash_rows:
        inflow = round_money(Decimal(str(r.inflow)))
        outflow = round_money(Decimal(str(r.outflow)))
        total_inflow = round_money(total_inflow + inflow)
        total_outflow = round_money(total_outflow + outflow)
        breakdown.append(
            {
                "source_type": r.source_type or "MANUAL",
                "cash_inflow": str(inflow),
                "cash_outflow": str(outflow),
                "net_cash": str(round_money(inflow - outflow)),
            }
        )
    return {
        "breakdown": breakdown,
        "total_inflow": str(total_inflow),
        "total_outflow": str(total_outflow),
        "net_cash_flow": str(round_money(total_inflow - total_outflow)),
    }


POSTING_RULES_28 = [
    {"code": "PR-01", "event": "Sales Delivery Post (Goods Issue)", "dr": "5100 COGS", "cr": "1310 Merchandise Inventory"},
    {"code": "PR-02", "event": "Sales Invoice Post", "dr": "1210 Accounts Receivable", "cr": "4100 Sales Revenue + 2210 Output VAT"},
    {"code": "PR-03", "event": "Sales Credit Note / Return", "dr": "4190 Sales Returns + 2210 Output VAT", "cr": "1210 Accounts Receivable"},
    {"code": "PR-04", "event": "Customer Receipt Allocation", "dr": "1110/1120 Cash/Bank", "cr": "1210 Accounts Receivable"},
    {"code": "PR-05", "event": "Customer Advance / Deposit", "dr": "1110/1120 Cash/Bank", "cr": "2140 Customer Advances"},
    {"code": "PR-06", "event": "Customer Advance Settlement", "dr": "2140 Customer Advances", "cr": "1210 Accounts Receivable"},
    {"code": "PR-07", "event": "POS Cash/KHQR Sale Post", "dr": "1110/1130 Cash/KHQR", "cr": "4100 Sales Revenue + 2210 VAT (+COGS/Inv)"},
    {"code": "PR-08", "event": "POS Shift Cash Over/Short", "dr": "6900 Rounding/Over-Short (or 1110)", "cr": "1110 Cash (or 6900)"},
    {"code": "PR-09", "event": "Goods Receipt (GRN) Post", "dr": "1310 Merchandise Inventory", "cr": "2120 GRNI Clearing"},
    {"code": "PR-10", "event": "Supplier Bill Post (Matched)", "dr": "2120 GRNI Clearing + 1250 Input VAT", "cr": "2110 Accounts Payable"},
    {"code": "PR-11", "event": "Purchase Price Variance (PPV)", "dr": "5110 Purchase Price Variance", "cr": "2120 GRNI Clearing"},
    {"code": "PR-12", "event": "Supplier Payment", "dr": "2110 Accounts Payable", "cr": "1110/1120 Cash/Bank"},
    {"code": "PR-13", "event": "Vendor Prepayment", "dr": "1260 Vendor Prepayments", "cr": "1120 Bank"},
    {"code": "PR-14", "event": "Inventory Adjustment (Loss/Gain)", "dr": "5200/1310 Inv Adj/Inv", "cr": "1310/5120 Inv/Inv Gain"},
    {"code": "PR-15", "event": "Inter-Warehouse Transfer Dispatch", "dr": "1350 Inventory In-Transit", "cr": "1310 Source Warehouse Inv"},
    {"code": "PR-16", "event": "Inter-Warehouse Transfer Receipt", "dr": "1310 Dest Warehouse Inv", "cr": "1350 Inventory In-Transit"},
    {"code": "PR-17", "event": "Landed Cost Capitalization", "dr": "1310 Inventory", "cr": "2120 GRNI / 2110 Freight AP"},
    {"code": "PR-18", "event": "MFG Material Issue to WIP", "dr": "1320 Work In Progress", "cr": "1310 Raw/Merchandise Inv"},
    {"code": "PR-19", "event": "MFG Finished Goods Completion", "dr": "1330 Finished Goods", "cr": "1320 WIP + 5300 Mfg Absorption"},
    {"code": "PR-20", "event": "Payroll Run Post (Accrual)", "dr": "6110 Salaries + 6120 NSSF ER", "cr": "2151 Salaries + 2152 ToS + 2153 NSSF"},
    {"code": "PR-21", "event": "Payroll Disbursement", "dr": "2151 Salaries Payable", "cr": "1120 Bank"},
    {"code": "PR-22", "event": "GDT Tax & NSSF Remittance", "dr": "2152 ToS + 2153 NSSF + 2210 Net VAT", "cr": "1120 Bank"},
    {"code": "PR-23", "event": "Employee Expense Claim Post", "dr": "6210 Operating Expense", "cr": "2130 Expense Claims Payable"},
    {"code": "PR-24", "event": "Fixed Asset Capitalization", "dr": "1520/1500 Fixed Assets", "cr": "2110 AP / 1120 Bank"},
    {"code": "PR-25", "event": "Monthly Depreciation Post", "dr": "6410 Depreciation Expense", "cr": "1590 Accumulated Depreciation"},
    {"code": "PR-26", "event": "Fixed Asset Disposal Gain/Loss", "dr": "1120 Cash + 1590 Accum Depr", "cr": "1520 Asset + 4810 Gain (or Loss)"},
    {"code": "PR-27", "event": "Realized FX Gain / Loss", "dr": "1120/2110 (or 6820 FX Loss)", "cr": "4820 Realized FX Gain (or AP/AR)"},
    {"code": "PR-28", "event": "Unrealized FX Revaluation & Period Close", "dr": "AR/AP/Cash / Revenue", "cr": "4800/6820 / 3200 Retained Earnings"},
]


@router.get("/posting-rules")
async def list_posting_rules(ctx: CurrentUserContext = Depends(get_current_user)):
    """SRS Appendix F: 28 automated General Ledger posting rules (PR-01..PR-28)."""
    enforce_permission(ctx, "accounting.view")
    return POSTING_RULES_28


@router.get("/fx-revaluation")
async def list_fx_revaluations(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "accounting.view")
    res = await db.execute(select(AccFxRevaluationRun).where(AccFxRevaluationRun.company_id == ctx.company_id).order_by(AccFxRevaluationRun.reval_date.desc()))
    return [{"id": str(r.id), "reval_date": r.reval_date.isoformat(), "currency": r.currency, "closing_rate": str(r.closing_rate), "gain_loss_base": str(r.gain_loss_base), "status": r.status} for r in res.scalars().all()]


@router.get("/tax-ledger")
async def list_tax_ledger(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "accounting.view")
    res = await db.execute(select(AccTaxLedgerEntry).where(AccTaxLedgerEntry.company_id == ctx.company_id).order_by(AccTaxLedgerEntry.posting_date.desc()).limit(200))
    return [{"id": str(t.id), "tax_type": t.tax_type, "source_doc_type": t.source_doc_type, "posting_date": t.posting_date.isoformat(), "taxable_base": str(t.taxable_base), "tax_amount_base": str(t.tax_amount_base)} for t in res.scalars().all()]


@receivables_router.get("/receipts")
async def ar_list_receipts(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "receivables.view")
    res = await db.execute(select(AccPayment).where(AccPayment.company_id == ctx.company_id, AccPayment.payment_type == "RECEIPT").order_by(AccPayment.payment_date.desc()))
    return [{"id": str(p.id), "doc_no": p.doc_no, "payment_date": p.payment_date.isoformat(), "currency": p.currency, "amount_base": str(p.amount_base), "status": p.status} for p in res.scalars().all()]


@receivables_router.post("/receipts", status_code=201)
async def ar_create_receipt(
    payload: PaymentCreateRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    payload.payment_type = "RECEIPT"
    payload.partner_type = "CUSTOMER"
    return await create_payment(payload=payload, idempotency_key=idempotency_key, ctx=ctx, db=db)


@receivables_router.get("/aging")
async def ar_aging_report(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "receivables.view")
    invs = (await db.execute(select(SalesInvoice).where(SalesInvoice.company_id == ctx.company_id, SalesInvoice.status.in_(["POSTED", "PARTIALLY_PAID"])))).scalars().all()
    return [{"id": str(i.id), "doc_no": i.doc_no, "customer_id": str(i.customer_id), "due_date": i.due_date.isoformat(), "balance_due_txn": str(i.balance_due_txn), "currency": i.currency} for i in invs]


@payables_router.get("/bills")
async def ap_list_bills(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "payables.view")
    bills = (await db.execute(select(PurSupplierBill).where(PurSupplierBill.company_id == ctx.company_id).order_by(PurSupplierBill.bill_date.desc()))).scalars().all()
    return [{"id": str(b.id), "doc_no": b.doc_no, "supplier_id": str(b.supplier_id), "bill_date": b.bill_date.isoformat(), "due_date": b.due_date.isoformat(), "total_amount_base": str(b.total_amount_base), "balance_due_txn": str(b.balance_due_txn), "status": b.status, "match_status": b.match_status} for b in bills]


@payables_router.post("/payments", status_code=201)
async def ap_create_payment(
    payload: PaymentCreateRequest,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    payload.payment_type = "VENDOR_PAYMENT"
    payload.partner_type = "SUPPLIER"
    return await create_payment(payload=payload, idempotency_key=idempotency_key, ctx=ctx, db=db)


@payables_router.get("/aging")
async def ap_aging_report(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "payables.view")
    bills = (await db.execute(select(PurSupplierBill).where(PurSupplierBill.company_id == ctx.company_id, PurSupplierBill.status.in_(["POSTED", "PARTIALLY_PAID"])))).scalars().all()
    return [{"id": str(b.id), "doc_no": b.doc_no, "supplier_id": str(b.supplier_id), "due_date": b.due_date.isoformat(), "balance_due_txn": str(b.balance_due_txn), "currency": b.currency} for b in bills]


@cash_router.get("/accounts")
async def cash_list_accounts(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "cash.view")
    accts = (await db.execute(select(AccBankAccount).where(AccBankAccount.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(a.id), "code": a.code, "name_en": a.name_en, "name_km": a.name_km, "account_kind": a.account_kind, "currency": a.currency} for a in accts]


@cash_router.get("/closings")
async def cash_list_closings(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "cash.view")
    rows = (await db.execute(select(CashClosing).where(CashClosing.company_id == ctx.company_id).order_by(CashClosing.closing_date.desc()))).scalars().all()
    return [{"id": str(c.id), "closing_date": c.closing_date.isoformat(), "expected_balance_base": str(c.expected_balance_base), "counted_balance_base": str(c.counted_balance_base), "variance_base": str(c.variance_base), "status": c.status} for c in rows]
