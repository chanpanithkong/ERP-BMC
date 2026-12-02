import uuid
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, round_fx, round_money
from app.core.deps import get_current_user
from app.core.exceptions import bad_request, not_found
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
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
    AccJournalEntry,
    AccJournalLine,
    AccPayment,
)
from app.modules.purchasing.models import PurSupplierBill
from app.modules.sales.models import SalesInvoice

router = APIRouter(prefix="/accounting", tags=["M13-M16 Accounting, AR, AP & Banking"])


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
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "accounting.post")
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
    await db.commit()
    return {
        "id": str(je.id),
        "je_no": je.je_no,
        "status": je.status,
        "total_debit_base": str(je.total_debit_base),
        "total_credit_base": str(je.total_credit_base),
    }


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
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "accounting.post")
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
    await db.commit()
    return {
        "id": str(pay.id),
        "doc_no": pay.doc_no,
        "amount_base": str(pay.amount_base),
        "journal_entry_id": str(pay.journal_entry_id),
    }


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
