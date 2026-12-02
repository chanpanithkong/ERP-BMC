import uuid
from decimal import Decimal
from typing import Optional
from sqlalchemy import CheckConstraint, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CompanyScopedMixin
from app.db.types import GUID


class CrmCustomer(CompanyScopedMixin, Base):
    __tablename__ = "crm_customers"
    __table_args__ = (
        UniqueConstraint("company_id", "customer_code", name="uq_crm_cust_code"),
        CheckConstraint("credit_limit_base >= 0", name="ck_cust_credit_nonneg"),
    )

    customer_code: Mapped[str] = mapped_column(String(30), nullable=False)
    customer_type: Mapped[str] = mapped_column(String(20), nullable=False, default="CORPORATE")  # INDIVIDUAL, CORPORATE
    name_en: Mapped[str] = mapped_column(String(160), nullable=False)
    name_km: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True, index=True)
    email: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    telegram_id: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    vat_tin: Mapped[Optional[str]] = mapped_column(String(40), nullable=True, index=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    payment_terms: Mapped[str] = mapped_column(String(30), nullable=False, default="NET_30")
    credit_limit_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    credit_status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")  # ACTIVE, ON_HOLD, BLOCKED
    customer_tier: Mapped[str] = mapped_column(String(40), nullable=False, default="STANDARD")
    loyalty_points: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0.00"))


class CrmLead(CompanyScopedMixin, Base):
    __tablename__ = "crm_leads"

    title: Mapped[str] = mapped_column(String(160), nullable=False)
    contact_name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    source: Mapped[str] = mapped_column(String(50), nullable=False, default="DIRECT")
    estimated_value_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    stage: Mapped[str] = mapped_column(String(30), nullable=False, default="NEW")  # NEW, QUALIFIED, PROPOSAL, NEGOTIATION, WON, LOST
    probability_pct: Mapped[int] = mapped_column(nullable=False, default=20)
    converted_customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("crm_customers.id"), nullable=True)
