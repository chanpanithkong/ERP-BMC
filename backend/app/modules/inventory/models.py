import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CompanyScopedMixin
from app.db.types import GUID


class WmsWarehouse(CompanyScopedMixin, Base):
    __tablename__ = "wms_warehouses"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_wms_wh_code"),)

    code: Mapped[str] = mapped_column(String(25), nullable=False)
    name_en: Mapped[str] = mapped_column(String(140), nullable=False)
    name_km: Mapped[str] = mapped_column(String(140), nullable=False, default="")
    address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class WmsBin(CompanyScopedMixin, Base):
    __tablename__ = "wms_bins"
    __table_args__ = (UniqueConstraint("warehouse_id", "code", name="uq_wms_bin_code"),)

    warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False, index=True)
    zone_type: Mapped[str] = mapped_column(String(25), nullable=False, default="PICK_FACE")  # RECEIVING, BULK, PICK_FACE, QUARANTINE, DISPATCH
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    max_units: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class InvStockBalance(CompanyScopedMixin, Base):
    __tablename__ = "inv_stock_balances"
    __table_args__ = (
        UniqueConstraint("company_id", "warehouse_id", "product_id", name="uq_inv_balance_wh_prod"),
        CheckConstraint("qty_on_hand >= 0", name="ck_inv_on_hand_nonneg"),
        CheckConstraint("qty_reserved >= 0", name="ck_inv_reserved_nonneg"),
    )

    warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False, index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False, index=True)
    qty_on_hand: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0.000000"))
    qty_reserved: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0.000000"))
    wac_unit_cost: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))


class InvCostLayer(CompanyScopedMixin, Base):
    __tablename__ = "inv_cost_layers"
    __table_args__ = (CheckConstraint("remaining_qty >= 0", name="ck_cost_layer_rem_nonneg"),)

    warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False, index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(30), nullable=False)
    source_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False)
    lot_no: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    serial_no: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    original_qty: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    remaining_qty: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    unit_cost_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class InvStockLedger(CompanyScopedMixin, Base):
    __tablename__ = "inv_stock_ledger"

    warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False, index=True)
    bin_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("wms_bins.id"), nullable=True)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False, index=True)
    txn_type: Mapped[str] = mapped_column(String(25), nullable=False, index=True)  # GRN_IN, DO_OUT, POS_OUT, TRF_OUT, TRF_IN, ADJ_IN, ADJ_OUT, MFG_IN, MFG_OUT, SR_IN, PR_OUT
    doc_type: Mapped[str] = mapped_column(String(30), nullable=False)
    doc_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False)
    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    qty_delta: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    unit_cost_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    total_cost_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    running_qty_on_hand: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    lot_no: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    serial_no: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    posted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class InvStockReservation(CompanyScopedMixin, Base):
    __tablename__ = "inv_stock_reservations"

    warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    source_type: Mapped[str] = mapped_column(String(30), nullable=False)  # SALES_ORDER
    source_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    qty_reserved: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")  # ACTIVE, CONSUMED, RELEASED


class InvStockAdjustment(CompanyScopedMixin, Base):
    __tablename__ = "inv_stock_adjustments"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_inv_adj_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    qty_delta: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    unit_cost_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(50), nullable=False)  # DAMAGE, SHRINKAGE, CYCLE_COUNT, OPENING
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT")
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)


class WmsStockTransfer(CompanyScopedMixin, Base):
    __tablename__ = "wms_stock_transfers"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_wms_trf_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    from_warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False)
    to_warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    qty: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    transferred_unit_cost: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT")  # DRAFT, IN_TRANSIT, RECEIVED, CANCELLED


class WmsQualityInspection(CompanyScopedMixin, Base):
    __tablename__ = "quality_inspections"

    source_type: Mapped[str] = mapped_column(String(30), nullable=False, default="GRN")
    source_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    qty_inspected: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    qty_passed: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    qty_failed: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PASSED")


class WmsPutawayTask(CompanyScopedMixin, Base):
    __tablename__ = "putaway_tasks"

    grn_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False)
    bin_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("wms_bins.id"), nullable=True)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    qty: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")


class WmsPickList(CompanyScopedMixin, Base):
    __tablename__ = "pick_lists"

    sales_order_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="OPEN")


class WmsPickListLine(CompanyScopedMixin, Base):
    __tablename__ = "pick_list_lines"

    pick_list_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pick_lists.id"), nullable=False, index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    bin_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("wms_bins.id"), nullable=True)
    qty_to_pick: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    qty_picked: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))


class WmsPackage(CompanyScopedMixin, Base):
    __tablename__ = "packages"

    delivery_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    package_no: Mapped[str] = mapped_column(String(40), nullable=False)
    weight_kg: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PACKED")


class InvStockCount(CompanyScopedMixin, Base):
    __tablename__ = "stock_counts"

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False)
    count_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="DRAFT")


class InvStockCountLine(CompanyScopedMixin, Base):
    __tablename__ = "stock_count_lines"

    stock_count_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("stock_counts.id"), nullable=False, index=True)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    system_qty: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    counted_qty: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    variance_qty: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
