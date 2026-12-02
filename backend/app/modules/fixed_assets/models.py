import uuid
from datetime import date
from decimal import Decimal
from typing import Optional
from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CompanyScopedMixin
from app.db.types import GUID


class FamAsset(CompanyScopedMixin, Base):
    __tablename__ = "fam_assets"
    __table_args__ = (
        UniqueConstraint("company_id", "asset_code", name="uq_fam_asset_code"),
        CheckConstraint("depreciation_method IN ('STRAIGHT_LINE', 'DECLINING_BALANCE')", name="ck_fam_method"),
    )

    asset_code: Mapped[str] = mapped_column(String(30), nullable=False)
    name_en: Mapped[str] = mapped_column(String(160), nullable=False)
    name_km: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="EQUIPMENT")
    acquisition_date: Mapped[date] = mapped_column(Date, nullable=False)
    acquisition_cost_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    salvage_value_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    useful_life_months: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    accumulated_depr_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    depreciation_method: Mapped[str] = mapped_column(String(30), nullable=False, default="STRAIGHT_LINE")
    asset_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    accum_depr_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    depr_expense_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    custodian_employee_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("hr_employees.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")  # ACTIVE, DISPOSED, FULLY_DEPRECIATED
