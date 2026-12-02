import uuid
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, convert_to_base, round_fx, round_money, to_decimal
from app.core.exceptions import bad_request, conflict, not_found, unprocessable
from app.modules.accounting.models import (
    AccAccount,
    AccBankAccount,
    AccFiscalPeriod,
    AccJournalEntry,
    AccJournalLine,
    AccPayment,
    AccPaymentAllocation,
)
from app.modules.admin.service import next_document_number, write_audit_log
from app.modules.org.models import OrgCompany


@dataclass
class JournalLineInput:
    account_code: str
    debit_base: Decimal = ZERO_MONEY
    credit_base: Decimal = ZERO_MONEY
    amount_txn: Optional[Decimal] = None
    description: str = ""
    cost_center_id: Optional[uuid.UUID] = None
    partner_type: Optional[str] = None
    partner_id: Optional[uuid.UUID] = None


async def get_open_period(db: AsyncSession, company_id: uuid.UUID, posting_date: date) -> AccFiscalPeriod:
    """BR-020: Validate posting_date falls inside an OPEN accounting period."""
    res = await db.execute(
        select(AccFiscalPeriod).where(
            AccFiscalPeriod.company_id == company_id,
            AccFiscalPeriod.start_date <= posting_date,
            AccFiscalPeriod.end_date >= posting_date,
        )
    )
    period = res.scalar_one_or_none()
    if not period:
        raise unprocessable(f"No accounting fiscal period configured for date {posting_date}", code="ERR_PERIOD_MISSING")
    if period.status != "OPEN":
        raise unprocessable(
            f"Posting rejected: fiscal period {period.period_code} is {period.status} (BR-020)",
            code="ERR_PERIOD_CLOSED",
        )
    return period


async def get_account_by_code(db: AsyncSession, company_id: uuid.UUID, code: str) -> AccAccount:
    res = await db.execute(
        select(AccAccount).where(
            AccAccount.company_id == company_id,
            AccAccount.code == code,
            AccAccount.is_active.is_(True),
        )
    )
    acct = res.scalar_one_or_none()
    if not acct:
        raise not_found("GL Account", code)
    return acct


async def post_journal_entry(
    db: AsyncSession,
    *,
    company_id: uuid.UUID,
    branch_id: Optional[uuid.UUID],
    actor_id: uuid.UUID,
    posting_date: date,
    description: str,
    lines: list[JournalLineInput],
    currency: str = "USD",
    fx_rate_to_base: Decimal = Decimal("1.00000000"),
    source_type: Optional[str] = None,
    source_id: Optional[uuid.UUID] = None,
) -> AccJournalEntry:
    """BR-019, BR-020, BR-021, BR-027: Atomic balanced double-entry journal posting."""
    if len(lines) < 2:
        raise unprocessable("Journal entry must have at least 2 lines (BR-019)")

    if source_type and source_id:
        existing_res = await db.execute(
            select(AccJournalEntry).where(
                AccJournalEntry.company_id == company_id,
                AccJournalEntry.source_type == source_type,
                AccJournalEntry.source_id == source_id,
            )
        )
        if existing_res.scalar_one_or_none():
            raise conflict(f"Duplicate GL posting prevented for {source_type}:{source_id} (BR-027)")

    period = await get_open_period(db, company_id, posting_date)

    total_dr = ZERO_MONEY
    total_cr = ZERO_MONEY
    je_lines: list[AccJournalLine] = []

    for idx, item in enumerate(lines, start=1):
        dr = round_money(item.debit_base)
        cr = round_money(item.credit_base)
        if dr < ZERO_MONEY or cr < ZERO_MONEY:
            raise unprocessable("Journal line amounts cannot be negative")
        if dr > ZERO_MONEY and cr > ZERO_MONEY:
            raise unprocessable("Journal line cannot have both non-zero debit and credit")
        if dr == ZERO_MONEY and cr == ZERO_MONEY:
            raise unprocessable("Journal line must have either debit or credit > 0")

        acct = await get_account_by_code(db, company_id, item.account_code)
        total_dr = round_money(total_dr + dr)
        total_cr = round_money(total_cr + cr)

        txn_amt = round_money(item.amount_txn) if item.amount_txn is not None else (dr if dr > ZERO_MONEY else cr)
        je_lines.append(
            AccJournalLine(
                company_id=company_id,
                branch_id=branch_id,
                line_no=idx,
                account_id=acct.id,
                cost_center_id=item.cost_center_id,
                partner_type=item.partner_type,
                partner_id=item.partner_id,
                description=item.description or description,
                debit_base=dr,
                credit_base=cr,
                amount_txn=txn_amt,
                created_by=actor_id,
                updated_by=actor_id,
            )
        )

    if total_dr != total_cr:
        raise unprocessable(
            f"Unbalanced journal entry: Debits ({total_dr}) != Credits ({total_cr}) (BR-019)",
            code="ERR_VALIDATION_UNBALANCED",
        )

    je_no = await next_document_number(db, company_id, "JE", prefix="JE", year=posting_date.year)
    now = datetime.now(timezone.utc)
    je = AccJournalEntry(
        company_id=company_id,
        branch_id=branch_id,
        period_id=period.id,
        je_no=je_no,
        posting_date=posting_date,
        source_type=source_type,
        source_id=source_id,
        description=description,
        currency=currency,
        fx_rate_to_base=round_fx(fx_rate_to_base),
        total_debit_base=total_dr,
        total_credit_base=total_cr,
        status="POSTED",
        posted_at=now,
        posted_by=actor_id,
        created_by=actor_id,
        updated_by=actor_id,
        lines=je_lines,
    )
    db.add(je)

    # Lock company base currency once any GL entry is posted (FR-024 / ASM-01)
    comp_res = await db.execute(select(OrgCompany).where(OrgCompany.id == company_id))
    company = comp_res.scalar_one_or_none()
    if company and not company.base_currency_locked:
        company.base_currency_locked = True

    await db.flush()
    await write_audit_log(
        db,
        company_id=company_id,
        actor_id=actor_id,
        entity_type="acc_journal_entries",
        entity_id=je.id,
        action="POST",
        before_after={"je_no": je_no, "total_debit_base": str(total_dr), "total_credit_base": str(total_cr)},
    )
    return je


async def reverse_journal_entry(
    db: AsyncSession,
    *,
    company_id: uuid.UUID,
    actor_id: uuid.UUID,
    journal_entry_id: uuid.UUID,
    reversal_date: date,
    reason: str,
) -> AccJournalEntry:
    """BR-021: Posted JEs are immutable; corrections create a linked reversal entry in an OPEN period."""
    res = await db.execute(
        select(AccJournalEntry).where(
            AccJournalEntry.id == journal_entry_id,
            AccJournalEntry.company_id == company_id,
        )
    )
    orig = res.scalar_one_or_none()
    if not orig:
        raise not_found("Journal Entry", journal_entry_id)
    if orig.status != "POSTED":
        raise bad_request("Only POSTED journal entries can be reversed")
    if orig.reversed_by_je_id is not None:
        raise conflict("Journal entry has already been reversed")

    period = await get_open_period(db, company_id, reversal_date)
    lines_res = await db.execute(
        select(AccJournalLine).where(AccJournalLine.journal_entry_id == orig.id).order_by(AccJournalLine.line_no)
    )
    orig_lines = lines_res.scalars().all()

    rev_lines: list[AccJournalLine] = []
    for idx, ln in enumerate(orig_lines, start=1):
        rev_lines.append(
            AccJournalLine(
                company_id=company_id,
                branch_id=ln.branch_id,
                line_no=idx,
                account_id=ln.account_id,
                cost_center_id=ln.cost_center_id,
                partner_type=ln.partner_type,
                partner_id=ln.partner_id,
                description=f"Reversal of {orig.je_no}: {reason}",
                debit_base=ln.credit_base,
                credit_base=ln.debit_base,
                amount_txn=ln.amount_txn,
                created_by=actor_id,
                updated_by=actor_id,
            )
        )

    rev_no = await next_document_number(db, company_id, "JE", prefix="JE", year=reversal_date.year)
    now = datetime.now(timezone.utc)
    rev = AccJournalEntry(
        company_id=company_id,
        branch_id=orig.branch_id,
        period_id=period.id,
        je_no=rev_no,
        posting_date=reversal_date,
        source_type="REVERSAL",
        source_id=orig.id,
        description=f"Reversal of {orig.je_no}: {reason}",
        currency=orig.currency,
        fx_rate_to_base=orig.fx_rate_to_base,
        total_debit_base=orig.total_credit_base,
        total_credit_base=orig.total_debit_base,
        status="POSTED",
        posted_at=now,
        posted_by=actor_id,
        reverses_je_id=orig.id,
        created_by=actor_id,
        updated_by=actor_id,
        lines=rev_lines,
    )
    db.add(rev)
    await db.flush()

    orig.status = "REVERSED"
    orig.reversed_by_je_id = rev.id
    await db.flush()

    await write_audit_log(
        db,
        company_id=company_id,
        actor_id=actor_id,
        entity_type="acc_journal_entries",
        entity_id=rev.id,
        action="REVERSE",
        before_after={"reversed_je_id": str(orig.id), "reversal_je_no": rev_no, "reason": reason},
    )
    return rev


async def record_ar_ap_payment(
    db: AsyncSession,
    *,
    company_id: uuid.UUID,
    branch_id: Optional[uuid.UUID],
    actor_id: uuid.UUID,
    payment_type: str,  # RECEIPT or VENDOR_PAYMENT
    partner_type: str,  # CUSTOMER or SUPPLIER
    partner_id: uuid.UUID,
    bank_account_id: uuid.UUID,
    payment_date: date,
    currency: str,
    fx_rate_to_base: Decimal,
    amount_txn: Decimal,
    allocations: list[dict],  # [{"target_id": UUID, "allocated_txn": Decimal}]
    reference_no: Optional[str] = None,
) -> AccPayment:
    """BR-014, BR-015, BR-016: Record AR receipt or AP payment with Realized FX Gain/Loss posting."""
    from app.modules.sales.models import SalesInvoice
    from app.modules.purchasing.models import PurSupplierBill

    amt_txn = round_money(amount_txn)
    rate_pay = round_fx(fx_rate_to_base)
    if amt_txn <= ZERO_MONEY:
        raise unprocessable("Payment amount must be > 0")

    bank_res = await db.execute(
        select(AccBankAccount).where(AccBankAccount.id == bank_account_id, AccBankAccount.company_id == company_id)
    )
    bank = bank_res.scalar_one_or_none()
    if not bank:
        raise not_found("Bank/Cash Account", bank_account_id)

    bank_gl_res = await db.execute(select(AccAccount).where(AccAccount.id == bank.gl_account_id))
    bank_gl = bank_gl_res.scalar_one()

    amt_base_paid = convert_to_base(amt_txn, rate_pay)
    doc_pfx = "PAY" if payment_type == "RECEIPT" else "PV"
    doc_no = await next_document_number(db, company_id, doc_pfx, prefix=doc_pfx, year=payment_date.year)

    payment = AccPayment(
        company_id=company_id,
        branch_id=branch_id,
        doc_no=doc_no,
        payment_type=payment_type,
        partner_type=partner_type,
        partner_id=partner_id,
        bank_account_id=bank_account_id,
        payment_date=payment_date,
        currency=currency,
        fx_rate_to_base=rate_pay,
        amount_txn=amt_txn,
        amount_base=amt_base_paid,
        unallocated_base=amt_base_paid,
        reference_no=reference_no,
        status="POSTED",
        created_by=actor_id,
        updated_by=actor_id,
    )
    db.add(payment)
    await db.flush()

    total_allocated_txn = ZERO_MONEY
    total_allocated_base_at_pay = ZERO_MONEY
    total_control_base_at_inv = ZERO_MONEY
    total_fx_diff = ZERO_MONEY

    for alloc in allocations:
        target_id = uuid.UUID(str(alloc["target_id"]))
        alloc_txn = round_money(to_decimal(alloc["allocated_txn"]))
        if alloc_txn <= ZERO_MONEY:
            continue

        if payment_type == "RECEIPT":
            inv_res = await db.execute(
                select(SalesInvoice).where(SalesInvoice.id == target_id, SalesInvoice.company_id == company_id).with_for_update()
            )
            doc = inv_res.scalar_one_or_none()
            if not doc or doc.status not in ("POSTED", "PARTIALLY_PAID"):
                raise bad_request(f"Invoice {target_id} is not open for payment")
            if alloc_txn > doc.balance_due_txn:
                raise unprocessable(f"Allocated amount {alloc_txn} exceeds invoice balance {doc.balance_due_txn}")
            doc.paid_amount_txn = round_money(doc.paid_amount_txn + alloc_txn)
            doc.balance_due_txn = round_money(doc.balance_due_txn - alloc_txn)
            doc.status = "PAID" if doc.balance_due_txn == ZERO_MONEY else "PARTIALLY_PAID"
            inv_rate = doc.fx_rate_to_base
            target_type = "SALES_INVOICE"
        else:
            bill_res = await db.execute(
                select(PurSupplierBill).where(PurSupplierBill.id == target_id, PurSupplierBill.company_id == company_id).with_for_update()
            )
            doc = bill_res.scalar_one_or_none()
            if not doc or doc.status not in ("POSTED", "PARTIALLY_PAID"):
                raise bad_request(f"Supplier Bill {target_id} is not open for payment")
            if alloc_txn > doc.balance_due_txn:
                raise unprocessable(f"Allocated amount {alloc_txn} exceeds bill balance {doc.balance_due_txn}")
            doc.paid_amount_txn = round_money(doc.paid_amount_txn + alloc_txn)
            doc.balance_due_txn = round_money(doc.balance_due_txn - alloc_txn)
            doc.status = "PAID" if doc.balance_due_txn == ZERO_MONEY else "PARTIALLY_PAID"
            inv_rate = doc.fx_rate_to_base
            target_type = "SUPPLIER_BILL"

        base_at_pay = convert_to_base(alloc_txn, rate_pay)
        base_at_inv = convert_to_base(alloc_txn, inv_rate)
        fx_diff = round_money(base_at_pay - base_at_inv)  # For RECEIPT: >0 is FX Gain; for VENDOR_PAYMENT: >0 is FX Loss

        db.add(
            AccPaymentAllocation(
                company_id=company_id,
                branch_id=branch_id,
                payment_id=payment.id,
                target_type=target_type,
                target_id=target_id,
                allocated_txn=alloc_txn,
                allocated_base_at_payment=base_at_pay,
                allocated_base_at_invoice=base_at_inv,
                fx_gain_loss_base=fx_diff,
                created_by=actor_id,
                updated_by=actor_id,
            )
        )
        total_allocated_txn = round_money(total_allocated_txn + alloc_txn)
        total_allocated_base_at_pay = round_money(total_allocated_base_at_pay + base_at_pay)
        total_control_base_at_inv = round_money(total_control_base_at_inv + base_at_inv)
        total_fx_diff = round_money(total_fx_diff + fx_diff)

    if total_allocated_txn > amt_txn:
        raise unprocessable("Total allocated amount exceeds payment amount")

    unallocated_base = round_money(amt_base_paid - total_allocated_base_at_pay)
    payment.unallocated_base = unallocated_base

    je_lines: list[JournalLineInput] = []
    if payment_type == "RECEIPT":
        je_lines.append(JournalLineInput(account_code=bank_gl.code, debit_base=amt_base_paid, description=f"Receipt {doc_no}"))
        if total_control_base_at_inv > ZERO_MONEY:
            je_lines.append(
                JournalLineInput(
                    account_code="1210",
                    credit_base=total_control_base_at_inv,
                    partner_type="CUSTOMER",
                    partner_id=partner_id,
                    description=f"AR Settlement {doc_no}",
                )
            )
        if unallocated_base > ZERO_MONEY:
            je_lines.append(
                JournalLineInput(
                    account_code="2140",  # Customer Advances Liability
                    credit_base=unallocated_base,
                    partner_type="CUSTOMER",
                    partner_id=partner_id,
                    description=f"Customer Advance {doc_no}",
                )
            )
        if total_fx_diff > ZERO_MONEY:
            je_lines.append(JournalLineInput(account_code="4820", credit_base=total_fx_diff, description="Realized FX Gain"))
        elif total_fx_diff < ZERO_MONEY:
            je_lines.append(JournalLineInput(account_code="6820", debit_base=abs(total_fx_diff), description="Realized FX Loss"))
    else:
        if total_control_base_at_inv > ZERO_MONEY:
            je_lines.append(
                JournalLineInput(
                    account_code="2110",
                    debit_base=total_control_base_at_inv,
                    partner_type="SUPPLIER",
                    partner_id=partner_id,
                    description=f"AP Settlement {doc_no}",
                )
            )
        if unallocated_base > ZERO_MONEY:
            je_lines.append(
                JournalLineInput(
                    account_code="1260",  # Vendor Prepayment Asset
                    debit_base=unallocated_base,
                    partner_type="SUPPLIER",
                    partner_id=partner_id,
                    description=f"Vendor Prepayment {doc_no}",
                )
            )
        je_lines.append(JournalLineInput(account_code=bank_gl.code, credit_base=amt_base_paid, description=f"Payment {doc_no}"))
        if total_fx_diff > ZERO_MONEY:
            je_lines.append(JournalLineInput(account_code="6820", debit_base=total_fx_diff, description="Realized FX Loss"))
        elif total_fx_diff < ZERO_MONEY:
            je_lines.append(JournalLineInput(account_code="4820", credit_base=abs(total_fx_diff), description="Realized FX Gain"))

    je = await post_journal_entry(
        db,
        company_id=company_id,
        branch_id=branch_id,
        actor_id=actor_id,
        posting_date=payment_date,
        description=f"{payment_type} {doc_no}",
        lines=je_lines,
        currency=currency,
        fx_rate_to_base=rate_pay,
        source_type="PAYMENT",
        source_id=payment.id,
    )
    payment.journal_entry_id = je.id
    await db.flush()
    return payment
