import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CompanyScopedMixin
from app.db.types import GUID, JSONType


class PosTerminal(CompanyScopedMixin, Base):
    __tablename__ = "pos_terminals"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_pos_term_code"),)

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class PosShift(CompanyScopedMixin, Base):
    __tablename__ = "pos_shifts"
    __table_args__ = (UniqueConstraint("company_id", "shift_no", name="uq_pos_shift_no"),)

    shift_no: Mapped[str] = mapped_column(String(30), nullable=False)
    terminal_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pos_terminals.id"), nullable=False)
    cashier_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("auth_users.id"), nullable=False)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    opening_float_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    opening_float_khr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0.00"))
    expected_cash_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    expected_cash_khr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0.00"))
    counted_cash_usd: Mapped[Optional[Decimal]] = mapped_column(Numeric(19, 4), nullable=True)
    counted_cash_khr: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 2), nullable=True)
    variance_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="OPEN")  # OPEN, VARIANCE_REVIEW, CLOSED
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)


class PosOrder(CompanyScopedMixin, Base):
    __tablename__ = "pos_orders"
    __table_args__ = (
        UniqueConstraint("company_id", "doc_no", name="uq_pos_order_doc_no"),
        UniqueConstraint("company_id", "client_uuid", name="uq_pos_order_client_uuid"),
    )

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    client_uuid: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False)  # Offline IndexedDB idempotency
    shift_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pos_shifts.id"), nullable=False, index=True)
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("crm_customers.id"), nullable=True)
    fx_rate_usd_khr: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False, default=Decimal("4050.00000000"))
    subtotal_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    tax_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    total_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    total_khr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    paid_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    paid_khr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("0.00"))
    paid_khqr_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    khqr_md5: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    change_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    payment_breakdown: Mapped[dict] = mapped_column(JSONType(), nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="POSTED")  # HELD, POSTED, REFUNDED
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)

    lines: Mapped[list["PosOrderLine"]] = relationship("PosOrderLine", back_populates="pos_order", cascade="all, delete-orphan")


class PosOrderLine(CompanyScopedMixin, Base):
    __tablename__ = "pos_order_lines"

    pos_order_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pos_orders.id"), nullable=False)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    qty: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    unit_price_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    discount_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("0.000"))
    tax_amount_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    line_total_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    cogs_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))

    pos_order: Mapped["PosOrder"] = relationship("PosOrder", back_populates="lines")
