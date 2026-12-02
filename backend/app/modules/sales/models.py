import uuid
from datetime import date
from decimal import Decimal
from typing import Optional
from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CompanyScopedMixin
from app.db.types import GUID


class SalesQuotation(CompanyScopedMixin, Base):
    __tablename__ = "sales_quotations"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_sales_qt_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    revision_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    customer_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("crm_customers.id"), nullable=False, index=True)
    quote_date: Mapped[date] = mapped_column(Date, nullable=False)
    valid_until: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    fx_rate_to_base: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False, default=Decimal("1.00000000"))
    subtotal_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    tax_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT")

    lines: Mapped[list["SalesQuotationLine"]] = relationship("SalesQuotationLine", back_populates="quotation", cascade="all, delete-orphan")


class SalesQuotationLine(CompanyScopedMixin, Base):
    __tablename__ = "sales_quotation_lines"

    quotation_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("sales_quotations.id"), nullable=False)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    qty: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    unit_price_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    discount_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("0.000"))
    tax_rate_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("10.000"))
    line_total_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)

    quotation: Mapped["SalesQuotation"] = relationship("SalesQuotation", back_populates="lines")


class SalesOrder(CompanyScopedMixin, Base):
    __tablename__ = "sales_orders"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_sales_so_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    quotation_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("sales_quotations.id"), nullable=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("crm_customers.id"), nullable=False, index=True)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False)
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    fx_rate_to_base: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False, default=Decimal("1.00000000"))
    subtotal_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    tax_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT")
    cancel_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    lines: Mapped[list["SalesOrderLine"]] = relationship("SalesOrderLine", back_populates="sales_order", cascade="all, delete-orphan")


class SalesOrderLine(CompanyScopedMixin, Base):
    __tablename__ = "sales_order_lines"

    sales_order_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("sales_orders.id"), nullable=False, index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    qty_ordered: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    qty_delivered: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0.000000"))
    qty_invoiced: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0.000000"))
    unit_price_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    discount_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("0.000"))
    tax_rate_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("10.000"))
    line_total_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)

    sales_order: Mapped["SalesOrder"] = relationship("SalesOrder", back_populates="lines")


class SalesDelivery(CompanyScopedMixin, Base):
    __tablename__ = "sales_deliveries"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_sales_do_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    sales_order_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("sales_orders.id"), nullable=False, index=True)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False)
    delivery_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT")
    total_cogs_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)

    lines: Mapped[list["SalesDeliveryLine"]] = relationship("SalesDeliveryLine", back_populates="delivery", cascade="all, delete-orphan")


class SalesDeliveryLine(CompanyScopedMixin, Base):
    __tablename__ = "sales_delivery_lines"

    delivery_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("sales_deliveries.id"), nullable=False)
    sales_order_line_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("sales_order_lines.id"), nullable=False)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    qty_delivered: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    cogs_unit_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))

    delivery: Mapped["SalesDelivery"] = relationship("SalesDelivery", back_populates="lines")


class SalesInvoice(CompanyScopedMixin, Base):
    __tablename__ = "sales_invoices"
    __table_args__ = (
        UniqueConstraint("company_id", "doc_no", name="uq_sales_inv_doc_no"),
        CheckConstraint("total_amount_txn >= 0", name="ck_inv_total_nonneg"),
    )

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    invoice_type: Mapped[str] = mapped_column(String(20), nullable=False, default="TAX_INVOICE")  # TAX_INVOICE, CREDIT_NOTE
    sales_order_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("sales_orders.id"), nullable=True)
    related_invoice_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("crm_customers.id"), nullable=False, index=True)
    invoice_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    fx_rate_to_base: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False, default=Decimal("1.00000000"))
    subtotal_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    tax_amount_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_amount_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_amount_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    paid_amount_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    balance_due_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT", index=True)
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)

    lines: Mapped[list["SalesInvoiceLine"]] = relationship("SalesInvoiceLine", back_populates="invoice", cascade="all, delete-orphan")


class SalesInvoiceLine(CompanyScopedMixin, Base):
    __tablename__ = "sales_invoice_lines"

    invoice_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("sales_invoices.id"), nullable=False)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    qty: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    unit_price_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    tax_rate_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("10.000"))
    tax_amount_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    line_total_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)

    invoice: Mapped["SalesInvoice"] = relationship("SalesInvoice", back_populates="lines")


class SalesReturn(CompanyScopedMixin, Base):
    __tablename__ = "sales_returns"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_sales_ret_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    invoice_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("sales_invoices.id"), nullable=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("crm_customers.id"), nullable=False, index=True)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False)
    return_date: Mapped[date] = mapped_column(Date, nullable=False)
    reason: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    total_refund_txn: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT")
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)


class SalesReturnLine(CompanyScopedMixin, Base):
    __tablename__ = "sales_return_lines"

    sales_return_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("sales_returns.id"), nullable=False, index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    qty_returned: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    unit_price_txn: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    line_total_txn: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
