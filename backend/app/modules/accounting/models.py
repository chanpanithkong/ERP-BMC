import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CompanyScopedMixin
from app.db.types import GUID


class AccAccount(CompanyScopedMixin, Base):
    __tablename__ = "acc_accounts"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_acc_account_code"),
        CheckConstraint("account_type IN ('ASSET', 'LIABILITY', 'EQUITY', 'REVENUE', 'COGS', 'EXPENSE')", name="ck_acc_type"),
    )

    parent_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("acc_accounts.id"), nullable=True)
    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name_en: Mapped[str] = mapped_column(String(160), nullable=False)
    name_km: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    account_type: Mapped[str] = mapped_column(String(20), nullable=False)
    normal_balance: Mapped[str] = mapped_column(String(10), nullable=False, default="DEBIT")
    is_control_account: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    control_subledger: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # AR, AP, INV, CASH
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class AccFiscalPeriod(CompanyScopedMixin, Base):
    __tablename__ = "acc_fiscal_periods"
    __table_args__ = (
        UniqueConstraint("company_id", "period_code", name="uq_acc_period_code"),
        CheckConstraint("status IN ('OPEN', 'SOFT_CLOSED', 'LOCKED')", name="ck_acc_period_status"),
    )

    fiscal_year: Mapped[int] = mapped_column(Integer, nullable=False)
    period_number: Mapped[int] = mapped_column(Integer, nullable=False)  # 1..12 or 13 (Year-end)
    period_code: Mapped[str] = mapped_column(String(20), nullable=False)  # e.g., 2026-12
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="OPEN")


class AccJournalEntry(CompanyScopedMixin, Base):
    __tablename__ = "acc_journal_entries"
    __table_args__ = (
        UniqueConstraint("company_id", "je_no", name="uq_acc_je_no"),
        UniqueConstraint("company_id", "source_type", "source_id", name="uq_acc_je_source_idempotent"),
        CheckConstraint("status IN ('DRAFT', 'PENDING_APPROVAL', 'POSTED', 'REVERSED')", name="ck_acc_je_status"),
    )

    period_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_fiscal_periods.id"), nullable=False)
    je_no: Mapped[str] = mapped_column(String(30), nullable=False)
    posting_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    source_type: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    source_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    fx_rate_to_base: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False, default=Decimal("1.00000000"))
    total_debit_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_credit_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT", index=True)
    posted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    posted_by: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    reversed_by_je_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    reverses_je_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)

    lines: Mapped[list["AccJournalLine"]] = relationship("AccJournalLine", back_populates="journal_entry", cascade="all, delete-orphan")


class AccJournalLine(CompanyScopedMixin, Base):
    __tablename__ = "acc_journal_lines"
    __table_args__ = (
        CheckConstraint("debit_base >= 0 AND credit_base >= 0", name="ck_je_line_nonneg"),
        CheckConstraint("NOT (debit_base > 0 AND credit_base > 0)", name="ck_je_line_mutex"),
    )

    journal_entry_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_journal_entries.id"), nullable=False, index=True)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False)
    account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_accounts.id"), nullable=False, index=True)
    cost_center_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    partner_type: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # CUSTOMER, SUPPLIER, EMPLOYEE
    partner_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    debit_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    credit_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    amount_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))

    journal_entry: Mapped["AccJournalEntry"] = relationship("AccJournalEntry", back_populates="lines")


class AccBankAccount(CompanyScopedMixin, Base):
    __tablename__ = "acc_bank_accounts"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_acc_bank_code"),)

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name_en: Mapped[str] = mapped_column(String(140), nullable=False)
    name_km: Mapped[str] = mapped_column(String(140), nullable=False, default="")
    account_kind: Mapped[str] = mapped_column(String(20), nullable=False, default="BANK")  # BANK, CASH, PETTY_CASH
    bank_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    account_number: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    gl_account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_accounts.id"), nullable=False)
    imprest_limit: Mapped[Optional[Decimal]] = mapped_column(Numeric(19, 4), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class AccPayment(CompanyScopedMixin, Base):
    __tablename__ = "acc_payments"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_acc_payment_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    payment_type: Mapped[str] = mapped_column(String(20), nullable=False)  # RECEIPT, VENDOR_PAYMENT, TRANSFER
    partner_type: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)  # CUSTOMER, SUPPLIER
    partner_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True, index=True)
    bank_account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_bank_accounts.id"), nullable=False)
    payment_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    fx_rate_to_base: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False, default=Decimal("1.00000000"))
    amount_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    amount_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    unallocated_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    reference_no: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="POSTED")
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("acc_journal_entries.id"), nullable=True)


class AccPaymentAllocation(CompanyScopedMixin, Base):
    __tablename__ = "acc_payment_allocations"

    payment_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_payments.id"), nullable=False, index=True)
    target_type: Mapped[str] = mapped_column(String(30), nullable=False)  # SALES_INVOICE, SUPPLIER_BILL
    target_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    allocated_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    allocated_base_at_payment: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    allocated_base_at_invoice: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    fx_gain_loss_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))


class AccBankReconciliation(CompanyScopedMixin, Base):
    __tablename__ = "acc_bank_reconciliations"

    bank_account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_bank_accounts.id"), nullable=False)
    statement_date: Mapped[date] = mapped_column(Date, nullable=False)
    statement_ending_balance: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    book_balance: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT")  # DRAFT, FINALIZED


class AccBankStatementLine(CompanyScopedMixin, Base):
    __tablename__ = "acc_bank_statement_lines"

    reconciliation_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_bank_reconciliations.id"), nullable=False)
    txn_date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    reference: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    matched_je_line_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    is_matched: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class AccFxRevaluationRun(CompanyScopedMixin, Base):
    __tablename__ = "fx_revaluation_runs"

    reval_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    closing_rate: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    gain_loss_base: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="POSTED")


class AccPeriodCloseRun(CompanyScopedMixin, Base):
    __tablename__ = "period_close_runs"

    period_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_fiscal_periods.id"), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(20), nullable=False, default="CLOSE")  # SOFT_CLOSE, CLOSE, REOPEN
    closing_je_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")


class AccTaxLedgerEntry(CompanyScopedMixin, Base):
    __tablename__ = "tax_ledger_entries"

    tax_type: Mapped[str] = mapped_column(String(30), nullable=False)  # VAT_OUTPUT, VAT_INPUT, WHT, TOS
    source_doc_type: Mapped[str] = mapped_column(String(30), nullable=False)
    source_doc_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    posting_date: Mapped[date] = mapped_column(Date, nullable=False)
    taxable_base: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    tax_amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)


class ArCustomerRefund(CompanyScopedMixin, Base):
    __tablename__ = "customer_refunds"

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    bank_account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_bank_accounts.id"), nullable=False)
    refund_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="POSTED")


class ArCollectionActivity(CompanyScopedMixin, Base):
    __tablename__ = "collection_activities"

    customer_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    invoice_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    activity_date: Mapped[date] = mapped_column(Date, nullable=False)
    channel: Mapped[str] = mapped_column(String(30), nullable=False, default="CALL")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")


class CashClosing(CompanyScopedMixin, Base):
    __tablename__ = "cash_closings"

    bank_account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_bank_accounts.id"), nullable=False)
    closing_date: Mapped[date] = mapped_column(Date, nullable=False)
    expected_balance_base: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    counted_balance_base: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    variance_base: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="CLOSED")
