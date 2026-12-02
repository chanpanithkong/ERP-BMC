import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CompanyScopedMixin
from app.db.types import GUID


class AprRule(CompanyScopedMixin, Base):
    __tablename__ = "apr_rules"

    document_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)  # PURCHASE_ORDER, SALES_ORDER, EXPENSE_CLAIM, PAYROLL_RUN, JOURNAL_ENTRY
    step_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    min_amount_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    approver_role_code: Mapped[str] = mapped_column(String(50), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class AprInstance(CompanyScopedMixin, Base):
    __tablename__ = "apr_instances"
    __table_args__ = (
        CheckConstraint("approved_by IS NULL OR approved_by <> submitted_by", name="ck_apr_sod_no_self_approve"),
    )

    document_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    document_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    document_no: Mapped[str] = mapped_column(String(30), nullable=False)
    amount_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    required_role_code: Mapped[str] = mapped_column(String(50), nullable=False)
    submitted_by: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False)
    approved_by: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="PENDING_APPROVAL", index=True)
