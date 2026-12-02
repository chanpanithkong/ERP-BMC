import uuid
from datetime import date
from decimal import Decimal
from typing import Optional
from sqlalchemy import Boolean, Date, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CompanyScopedMixin
from app.db.types import GUID


class PrjProject(CompanyScopedMixin, Base):
    __tablename__ = "prj_projects"
    __table_args__ = (UniqueConstraint("company_id", "project_code", name="uq_prj_code"),)

    project_code: Mapped[str] = mapped_column(String(30), nullable=False)
    name_en: Mapped[str] = mapped_column(String(160), nullable=False)
    customer_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("crm_customers.id"), nullable=True)
    budget_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")


class PrjTimesheet(CompanyScopedMixin, Base):
    __tablename__ = "prj_timesheets"

    project_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("prj_projects.id"), nullable=False, index=True)
    employee_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("hr_employees.id"), nullable=False)
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    hours: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    hourly_bill_rate_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    is_billable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_billed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="SUBMITTED")
