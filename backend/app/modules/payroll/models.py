import uuid
from datetime import date
from decimal import Decimal
from typing import Optional
from sqlalchemy import CheckConstraint, Date, ForeignKey, Integer, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CompanyScopedMixin
from app.db.types import GUID, JSONType


class PayStatutoryConfig(CompanyScopedMixin, Base):
    """Effective-dated Cambodia statutory NSSF & ToS configuration (never hardcoded)."""

    __tablename__ = "pay_statutory_configs"

    config_name: Mapped[str] = mapped_column(String(100), nullable=False, default="Cambodia Statutory NSSF & ToS")
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    nssf_wage_floor_khr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("600000.00"))
    nssf_wage_ceiling_khr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("1500000.00"))
    nssf_occ_risk_er_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("0.800"))
    nssf_health_er_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("2.600"))
    nssf_pension_er_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("2.000"))
    nssf_pension_ee_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("2.000"))
    tos_dependent_relief_khr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False, default=Decimal("150000.00"))
    tos_non_resident_pct: Mapped[Decimal] = mapped_column(Numeric(6, 3), nullable=False, default=Decimal("20.000"))
    tos_brackets_khr: Mapped[list] = mapped_column(
        JSONType(),
        nullable=False,
        default=lambda: [
            {"up_to": "1500000", "rate_pct": "0"},
            {"up_to": "2000000", "rate_pct": "5"},
            {"up_to": "8500000", "rate_pct": "10"},
            {"up_to": "12500000", "rate_pct": "15"},
            {"up_to": None, "rate_pct": "20"},
        ],
    )


class PayLoan(CompanyScopedMixin, Base):
    __tablename__ = "pay_loans"

    employee_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("hr_employees.id"), nullable=False, index=True)
    principal_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    monthly_installment_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    remaining_balance_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")  # ACTIVE, PAID_OFF


class PayRun(CompanyScopedMixin, Base):
    __tablename__ = "pay_runs"
    __table_args__ = (UniqueConstraint("company_id", "run_code", name="uq_pay_run_code"),)

    run_code: Mapped[str] = mapped_column(String(30), nullable=False)  # PAYR-2026-12
    pay_year: Mapped[int] = mapped_column(Integer, nullable=False)
    pay_month: Mapped[int] = mapped_column(Integer, nullable=False)
    fx_rate_usd_khr: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False, default=Decimal("4050.00000000"))
    total_gross_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_nssf_ee_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_nssf_er_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_tos_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    total_net_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT")  # DRAFT, PENDING_APPROVAL, APPROVED, POSTED
    approved_by: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)

    payslips: Mapped[list["PayPayslip"]] = relationship("PayPayslip", back_populates="payroll_run", cascade="all, delete-orphan")


class PayPayslip(CompanyScopedMixin, Base):
    __tablename__ = "pay_payslips"
    __table_args__ = (CheckConstraint("net_pay_base >= 0", name="ck_payslip_net_nonneg"),)

    payroll_run_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pay_runs.id"), nullable=False, index=True)
    employee_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("hr_employees.id"), nullable=False, index=True)
    basic_salary_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)
    allowances_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    overtime_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    bonuses_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    loan_deduction_usd: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False, default=Decimal("0.0000"))
    gross_khr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    nssf_contributory_khr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    nssf_ee_khr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    nssf_er_khr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    taxable_salary_khr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    tos_khr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    net_pay_khr: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    net_pay_base: Mapped[Decimal] = mapped_column(Numeric(19, 4), nullable=False)

    payroll_run: Mapped["PayRun"] = relationship("PayRun", back_populates="payslips")


class PayStatutoryRateTable(CompanyScopedMixin, Base):
    __tablename__ = "statutory_rate_tables"

    code: Mapped[str] = mapped_column(String(40), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False, default="KHR")


class PayStatutoryBracket(CompanyScopedMixin, Base):
    __tablename__ = "statutory_brackets"

    table_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("statutory_rate_tables.id"), nullable=False, index=True)
    min_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    max_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    rate_pct: Mapped[Decimal] = mapped_column(Numeric(7, 4), nullable=False)
    deduction_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))


class PayPayslipLine(CompanyScopedMixin, Base):
    __tablename__ = "payslip_lines"

    payslip_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pay_payslips.id"), nullable=False, index=True)
    line_type: Mapped[str] = mapped_column(String(20), nullable=False)  # EARNING, DEDUCTION, EMPLOYER_CONTRIB
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(String(160), nullable=False)
    amount_base: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
