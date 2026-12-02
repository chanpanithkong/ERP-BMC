import uuid
from datetime import date
from decimal import Decimal
from typing import Optional
from sqlalchemy import Boolean, Date, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CompanyScopedMixin
from app.db.types import GUID


class PurSupplier(CompanyScopedMixin, Base):
    __tablename__ = "pur_suppliers"
    __table_args__ = (UniqueConstraint("company_id", "supplier_code", name="uq_pur_supplier_code"),)

    supplier_code: Mapped[str] = mapped_column(String(30), nullable=False)
    name_en: Mapped[str] = mapped_column(String(160), nullable=False)
    name_km: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    vat_tin: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    payment_terms: Mapped[str] = mapped_column(String(30), nullable=False, default="NET_30")
    bank_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    bank_account_no: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class PurRequisition(CompanyScopedMixin, Base):
    __tablename__ = "pur_requisitions"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_pur_pr_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    cost_center_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    req_date: Mapped[date] = mapped_column(Date, nullable=False)
    estimated_total_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT")


class PurOrder(CompanyScopedMixin, Base):
    __tablename__ = "pur_orders"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_pur_po_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    revision_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    requisition_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    supplier_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pur_suppliers.id"), nullable=False, index=True)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False)
    cost_center_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    order_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    fx_rate_to_base: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False, default=Decimal("1.00000000"))
    subtotal_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    tax_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT", index=True)

    lines: Mapped[list["PurOrderLine"]] = relationship("PurOrderLine", back_populates="purchase_order", cascade="all, delete-orphan")


class PurOrderLine(CompanyScopedMixin, Base):
    __tablename__ = "pur_order_lines"

    purchase_order_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pur_orders.id"), nullable=False)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    qty_ordered: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    qty_received: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0.000000"))
    qty_billed: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0.000000"))
    unit_cost_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    tax_rate_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("10.000"))
    line_total_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)

    purchase_order: Mapped["PurOrder"] = relationship("PurOrder", back_populates="lines")


class PurGoodsReceipt(CompanyScopedMixin, Base):
    __tablename__ = "pur_goods_receipts"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_pur_grn_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    purchase_order_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pur_orders.id"), nullable=False, index=True)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False)
    receipt_date: Mapped[date] = mapped_column(Date, nullable=False)
    qc_status: Mapped[str] = mapped_column(String(25), nullable=False, default="PASSED")  # QUARANTINE, PASSED, PARTIAL_FAIL
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT")
    total_cost_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)

    lines: Mapped[list["PurGrnLine"]] = relationship("PurGrnLine", back_populates="grn", cascade="all, delete-orphan")


class PurGrnLine(CompanyScopedMixin, Base):
    __tablename__ = "pur_grn_lines"

    grn_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pur_goods_receipts.id"), nullable=False)
    purchase_order_line_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pur_order_lines.id"), nullable=False)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    qty_received: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    qty_accepted: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    qty_rejected: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0.000000"))
    unit_cost_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    lot_no: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    serial_no: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    grn: Mapped["PurGoodsReceipt"] = relationship("PurGoodsReceipt", back_populates="lines")


class PurSupplierBill(CompanyScopedMixin, Base):
    __tablename__ = "pur_supplier_bills"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_pur_bill_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    bill_type: Mapped[str] = mapped_column(String(20), nullable=False, default="BILL")  # BILL, DEBIT_NOTE
    supplier_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pur_suppliers.id"), nullable=False, index=True)
    purchase_order_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("pur_orders.id"), nullable=True)
    grn_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("pur_goods_receipts.id"), nullable=True)
    bill_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    fx_rate_to_base: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False, default=Decimal("1.00000000"))
    subtotal_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    tax_amount_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_amount_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_amount_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    paid_amount_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    balance_due_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    match_status: Mapped[str] = mapped_column(String(25), nullable=False, default="UNMATCHED")  # MATCHED, VARIANCE_HOLD, OVERRIDDEN, UNMATCHED
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT", index=True)
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)

    lines: Mapped[list["PurBillLine"]] = relationship("PurBillLine", back_populates="bill", cascade="all, delete-orphan")


class PurBillLine(CompanyScopedMixin, Base):
    __tablename__ = "pur_bill_lines"

    bill_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pur_supplier_bills.id"), nullable=False)
    product_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=True)
    purchase_order_line_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    qty: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    unit_cost_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    tax_rate_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("10.000"))
    tax_amount_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    line_total_txn: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)

    bill: Mapped["PurSupplierBill"] = relationship("PurSupplierBill", back_populates="lines")
