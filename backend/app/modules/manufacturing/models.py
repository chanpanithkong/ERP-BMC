import uuid
from datetime import date
from decimal import Decimal
from typing import Optional
from sqlalchemy import Date, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CompanyScopedMixin
from app.db.types import GUID


class MfgBom(CompanyScopedMixin, Base):
    __tablename__ = "mfg_boms"
    __table_args__ = (UniqueConstraint("company_id", "bom_code", "bom_version", name="uq_mfg_bom_code_ver"),)

    bom_code: Mapped[str] = mapped_column(String(30), nullable=False)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    bom_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    output_qty: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("1.000000"))
    is_active: Mapped[bool] = mapped_column(default=True, nullable=False)

    lines: Mapped[list["MfgBomLine"]] = relationship("MfgBomLine", back_populates="bom", cascade="all, delete-orphan")


class MfgBomLine(CompanyScopedMixin, Base):
    __tablename__ = "mfg_bom_lines"

    bom_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mfg_boms.id"), nullable=False)
    component_product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    qty_required: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    scrap_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("0.000"))

    bom: Mapped["MfgBom"] = relationship("MfgBom", back_populates="lines")


class MfgWorkOrder(CompanyScopedMixin, Base):
    __tablename__ = "mfg_work_orders"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_mfg_wo_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(30), nullable=False)
    bom_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mfg_boms.id"), nullable=False)
    warehouse_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=False)
    planned_qty: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    completed_qty: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False, default=Decimal("0.000000"))
    direct_labor_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    overhead_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_wip_cost_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT")  # DRAFT, IN_PROGRESS, COMPLETED
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
