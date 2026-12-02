import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CompanyScopedMixin
from app.db.types import GUID


class HrEmployee(CompanyScopedMixin, Base):
    __tablename__ = "hr_employees"
    __table_args__ = (UniqueConstraint("company_id", "emp_code", name="uq_hr_emp_code"),)

    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("auth_users.id"), nullable=True)
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("org_departments.id"), nullable=True)
    emp_code: Mapped[str] = mapped_column(String(30), nullable=False)
    full_name_en: Mapped[str] = mapped_column(String(160), nullable=False)
    full_name_km: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    position_title: Mapped[str] = mapped_column(String(120), nullable=False, default="Staff")
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    national_id: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    nssf_no: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    is_resident: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    tax_dependents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    join_date: Mapped[date] = mapped_column(Date, nullable=False)
    contract_expiry_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    base_salary_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    default_allowance_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    bank_account_no: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class HrAttendanceLog(CompanyScopedMixin, Base):
    __tablename__ = "hr_attendance_logs"

    employee_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("hr_employees.id"), nullable=False, index=True)
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    check_in: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    check_out: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    overtime_hours: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PRESENT")  # PRESENT, LATE, ABSENT, LEAVE


class HrLeaveRequest(CompanyScopedMixin, Base):
    __tablename__ = "hr_leave_requests"

    employee_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("hr_employees.id"), nullable=False, index=True)
    leave_type: Mapped[str] = mapped_column(String(30), nullable=False)  # ANNUAL, SICK, MATERNITY, UNPAID, SPECIAL
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    days_count: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="PENDING_APPROVAL")
    approved_by: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
