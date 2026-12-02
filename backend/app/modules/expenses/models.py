import uuid
from datetime import date
from decimal import Decimal
from typing import Optional
from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CompanyScopedMixin
from app.db.types import GUID


class ExpBudget(CompanyScopedMixin, Base):
    __tablename__ = "exp_budgets"

    name: Mapped[str] = mapped_column(String(140), nullable=False)
    fiscal_year: Mapped[int] = mapped_column(nullable=False)
    cost_center_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("org_cost_centers.id"), nullable=True)
    account_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("acc_accounts.id"), nullable=True)
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    enforcement_mode: Mapped[str] = mapped_column(String(15), nullable=False, default="STRICT")  # STRICT, WARN
    budget_amount_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    committed_amount_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    actual_amount_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))


class ExpClaim(CompanyScopedMixin, Base):
    __tablename__ = "exp_claims"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_exp_claim_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    employee_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("hr_employees.id"), nullable=True)
    cost_center_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("org_cost_centers.id"), nullable=True)
    expense_account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_accounts.id"), nullable=False)
    claim_date: Mapped[date] = mapped_column(Date, nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    fx_rate_to_base: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False, default=Decimal("1.00000000"))
    amount_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    tax_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    receipt_object_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT")
    approved_by: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
