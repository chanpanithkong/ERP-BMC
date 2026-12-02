import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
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


class CrmCustomerGroup(CompanyScopedMixin, Base):
    __tablename__ = "customer_groups"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_cust_group_code"),)

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_km: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    discount_pct: Mapped[Decimal] = mapped_column(Numeric(7, 4), nullable=False, default=Decimal("0.0000"))


class CrmPartyAddress(CompanyScopedMixin, Base):
    """SRS Cambodia Address Structure: Phum/Sangkat/Khan/Province + E.164 +855 phone."""

    __tablename__ = "party_addresses"

    party_type: Mapped[str] = mapped_column(String(20), nullable=False)  # CUSTOMER, SUPPLIER
    party_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    address_kind: Mapped[str] = mapped_column(String(20), nullable=False, default="BILLING")
    street: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    phum: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    sangkat: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    khan: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    province: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    phone_e164: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class CrmOpportunity(CompanyScopedMixin, Base):
    __tablename__ = "opportunities"

    lead_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("crm_leads.id"), nullable=True)
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("crm_customers.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    stage: Mapped[str] = mapped_column(String(30), nullable=False, default="QUALIFIED")
    expected_revenue_base: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    probability_pct: Mapped[Decimal] = mapped_column(Numeric(7, 4), nullable=False, default=Decimal("50.0000"))


class CrmActivity(CompanyScopedMixin, Base):
    __tablename__ = "crm_activities"

    entity_type: Mapped[str] = mapped_column(String(30), nullable=False)  # LEAD, OPPORTUNITY, CUSTOMER
    entity_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    activity_type: Mapped[str] = mapped_column(String(30), nullable=False, default="CALL")  # CALL, MEETING, EMAIL, TASK
    subject: Mapped[str] = mapped_column(String(180), nullable=False)
    due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class CrmLoyaltyProgram(CompanyScopedMixin, Base):
    __tablename__ = "loyalty_programs"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    points_per_usd: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("1.0000"))
    redeem_rate_usd_per_point: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0.010000"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class CrmLoyaltyTransaction(CompanyScopedMixin, Base):
    __tablename__ = "loyalty_transactions"

    program_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("loyalty_programs.id"), nullable=False)
    customer_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("crm_customers.id"), nullable=False, index=True)
    points_delta: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    source_doc_type: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    source_doc_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
