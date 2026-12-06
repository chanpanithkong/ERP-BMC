import uuid
from datetime import date
from decimal import Decimal
from typing import Optional
from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CompanyScopedMixin
from app.db.types import GUID


class MdmCategory(CompanyScopedMixin, Base):
    __tablename__ = "mdm_categories"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_mdm_cat_code"),)

    parent_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("mdm_categories.id"), nullable=True)
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name_en: Mapped[str] = mapped_column(String(140), nullable=False)
    name_km: Mapped[str] = mapped_column(String(140), nullable=False, default="")
    inv_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    cogs_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    rev_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)


class MdmBrand(CompanyScopedMixin, Base):
    __tablename__ = "mdm_brands"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_mdm_brand_code"),)

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_km: Mapped[str] = mapped_column(String(120), nullable=False, default="")


class MdmUom(CompanyScopedMixin, Base):
    __tablename__ = "mdm_uoms"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_mdm_uom_code"),)

    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name_en: Mapped[str] = mapped_column(String(80), nullable=False)
    name_km: Mapped[str] = mapped_column(String(80), nullable=False, default="")


class MdmUomConversion(CompanyScopedMixin, Base):
    __tablename__ = "mdm_uom_conversions"
    __table_args__ = (CheckConstraint("factor > 0", name="ck_uom_factor_pos"),)

    from_uom_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_uoms.id"), nullable=False)
    to_uom_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_uoms.id"), nullable=False)
    factor: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)


class MdmTax(CompanyScopedMixin, Base):
    __tablename__ = "mdm_taxes"
    __table_args__ = (
        UniqueConstraint("company_id", "code", name="uq_mdm_tax_code"),
        CheckConstraint("rate_pct >= 0", name="ck_tax_rate_nonneg"),
    )

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_km: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    tax_type: Mapped[str] = mapped_column(String(30), nullable=False, default="VAT")  # VAT, WHT, SPECIFIC, PLT
    rate_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("10.000"))
    effective_from: Mapped[date] = mapped_column(Date, nullable=False, default=date(2026, 1, 1))
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    output_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    input_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class MdmExchangeRate(CompanyScopedMixin, Base):
    __tablename__ = "mdm_exchange_rates"
    __table_args__ = (CheckConstraint("rate_to_base > 0", name="ck_fx_rate_pos"),)

    from_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    to_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    rate_to_base: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False)
    rate_type: Mapped[str] = mapped_column(String(20), nullable=False, default="OFFICIAL")  # OFFICIAL, BUY, SELL, PAYROLL
    effective_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    is_referenced: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class MdmProduct(CompanyScopedMixin, Base):
    __tablename__ = "mdm_products"
    __table_args__ = (
        UniqueConstraint("company_id", "sku", name="uq_mdm_product_sku"),
        CheckConstraint("costing_method IN ('FIFO', 'LIFO', 'WAC', 'SPECIFIC_ID')", name="ck_product_costing"),
        CheckConstraint("sales_price >= 0", name="ck_product_sales_price"),
        CheckConstraint("standard_cost >= 0", name="ck_product_std_cost"),
    )

    sku: Mapped[str] = mapped_column(String(64), nullable=False)
    barcode: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    item_type: Mapped[str] = mapped_column(String(20), nullable=False, default="STOCKABLE")
    name_en: Mapped[str] = mapped_column(String(180), nullable=False)
    name_km: Mapped[str] = mapped_column(String(180), nullable=False, default="")
    category_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("mdm_categories.id"), nullable=True)
    brand_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("mdm_brands.id"), nullable=True)
    base_uom_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("mdm_uoms.id"), nullable=True)
    tax_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("mdm_taxes.id"), nullable=True)
    costing_method: Mapped[str] = mapped_column(String(20), nullable=False, default="WAC")
    sales_price: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    standard_cost: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    reorder_point: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0.000000"))
    reorder_qty: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0.000000"))
    track_batch: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    track_serial: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    requires_qc: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class MdmPriceList(CompanyScopedMixin, Base):
    __tablename__ = "mdm_price_lists"

    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_km: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    customer_tier: Mapped[str] = mapped_column(String(40), nullable=False, default="STANDARD")
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class MdmPriceListItem(CompanyScopedMixin, Base):
    __tablename__ = "mdm_price_list_items"

    price_list_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_price_lists.id"), nullable=False)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    min_qty: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("1.000000"))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    max_discount_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("20.000"))


class MdmPaymentMethod(CompanyScopedMixin, Base):
    __tablename__ = "mdm_payment_methods"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_mdm_pm_code"),)

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name_en: Mapped[str] = mapped_column(String(100), nullable=False)
    name_km: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    gl_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    is_khqr: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
