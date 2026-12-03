import uuid
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, round_money
from app.core.deps import get_current_user
from app.core.exceptions import bad_request, not_found
from app.core.rbac import CurrentUserContext, enforce_permission, enforce_sod, mask_confidential_fields
from app.db.session import get_db
from app.modules.accounting.engine import JournalLineInput, post_journal_entry
from app.modules.accounting.models import AccTaxLedgerEntry
from app.modules.admin.service import next_document_number
from app.modules.hr.models import HrEmployee, HrLeaveRequest
from app.modules.payroll.engine import compute_cambodia_payroll_line
from app.modules.payroll.models import PayLoan, PayPayslip, PayRun, PayStatutoryConfig

hr_router = APIRouter(prefix="/hr", tags=["M17 Human Resources"])
payroll_router = APIRouter(prefix="/payroll", tags=["M18 Payroll (Cambodia ToS & NSSF)"])


class EmployeeCreate(BaseModel):
    emp_code: str
    full_name_en: str
    full_name_km: str = ""
    position_title: str = "Staff"
    phone: Optional[str] = None
    email: Optional[str] = None
    national_id: Optional[str] = None
    nssf_no: Optional[str] = None
    is_resident: bool = True
    tax_dependents: int = 0
    join_date: date
    base_salary_usd: Decimal
    default_allowance_usd: Decimal = Decimal("0.0000")


class LeaveCreate(BaseModel):
    employee_id: uuid.UUID
    leave_type: str
    start_date: date
    end_date: date
    days_count: Decimal
    reason: str = ""


class PayrollComputeRequest(BaseModel):
    pay_year: int
    pay_month: int
    fx_rate_usd_khr: Decimal = Decimal("4050.00000000")


@hr_router.get("/employees")
async def list_employees(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "hr.view")
    res = await db.execute(select(HrEmployee).where(HrEmployee.company_id == ctx.company_id))
    items = []
    for e in res.scalars().all():
        row = {
            "id": str(e.id),
            "emp_code": e.emp_code,
            "full_name_en": e.full_name_en,
            "full_name_km": e.full_name_km,
            "position_title": e.position_title,
            "national_id": e.national_id,
            "nssf_no": e.nssf_no,
            "tax_dependents": e.tax_dependents,
            "base_salary": str(e.base_salary_usd),
            "is_active": e.is_active,
        }
        items.append(mask_confidential_fields(row, ctx))
    return items


@hr_router.post("/employees", status_code=201)
async def create_employee(
    payload: EmployeeCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "hr.create")
    emp = HrEmployee(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        emp_code=payload.emp_code,
        full_name_en=payload.full_name_en,
        full_name_km=payload.full_name_km,
        position_title=payload.position_title,
        phone=payload.phone,
        email=payload.email,
        national_id=payload.national_id,
        nssf_no=payload.nssf_no,
        is_resident=payload.is_resident,
        tax_dependents=payload.tax_dependents,
        join_date=payload.join_date,
        base_salary_usd=round_money(payload.base_salary_usd),
        default_allowance_usd=round_money(payload.default_allowance_usd),
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(emp)
    await db.commit()
    return {"id": str(emp.id), "emp_code": emp.emp_code}


@hr_router.post("/leaves", status_code=201)
async def submit_leave(payload: LeaveCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    leave = HrLeaveRequest(
        company_id=ctx.company_id,
        employee_id=payload.employee_id,
        leave_type=payload.leave_type,
        start_date=payload.start_date,
        end_date=payload.end_date,
        days_count=payload.days_count,
        reason=payload.reason,
        status="PENDING_APPROVAL",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(leave)
    await db.commit()
    return {"id": str(leave.id), "status": leave.status}


@hr_router.post("/leaves/{leave_id}/approve")
async def approve_leave(leave_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "hr.approve")
    leave = (await db.execute(select(HrLeaveRequest).where(HrLeaveRequest.id == leave_id, HrLeaveRequest.company_id == ctx.company_id))).scalar_one_or_none()
    if not leave:
        raise not_found("Leave Request", leave_id)
    enforce_sod(leave.created_by, ctx.user_id, action="approve")
    leave.status = "APPROVED"
    leave.approved_by = ctx.user_id
    await db.commit()
    return {"id": str(leave.id), "status": leave.status}


@payroll_router.get("/runs")
async def list_payroll_runs(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "payroll.view")
    res = await db.execute(select(PayRun).where(PayRun.company_id == ctx.company_id))
    return [
        {
            "id": str(r.id),
            "run_code": r.run_code,
            "pay_year": r.pay_year,
            "pay_month": r.pay_month,
            "total_gross_base": str(r.total_gross_base),
            "total_nssf_ee_base": str(r.total_nssf_ee_base),
            "total_nssf_er_base": str(r.total_nssf_er_base),
            "total_tos_base": str(r.total_tos_base),
            "total_net_base": str(r.total_net_base),
            "status": r.status,
        }
        for r in res.scalars().all()
    ]


@payroll_router.post("/runs/compute", status_code=201)
async def compute_payroll_run(
    payload: PayrollComputeRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "payroll.create")
    pay_date = date(payload.pay_year, payload.pay_month, 1)
    cfg = (
        await db.execute(
            select(PayStatutoryConfig)
            .where(
                PayStatutoryConfig.company_id == ctx.company_id,
                PayStatutoryConfig.effective_from <= pay_date,
            )
            .order_by(PayStatutoryConfig.effective_from.desc())
        )
    ).scalars().first()

    emps = (
        await db.execute(
            select(HrEmployee).where(HrEmployee.company_id == ctx.company_id, HrEmployee.is_active.is_(True))
        )
    ).scalars().all()
    if not emps:
        raise bad_request("No active employees found for payroll calculation")

    run_code = await next_document_number(
        db, ctx.company_id, "PAYR", prefix="PAYR", year=payload.pay_year, monthly=True, month=payload.pay_month
    )
    run = PayRun(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        run_code=run_code,
        pay_year=payload.pay_year,
        pay_month=payload.pay_month,
        fx_rate_usd_khr=payload.fx_rate_usd_khr,
        status="PENDING_APPROVAL",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(run)
    await db.flush()

    tot_gross = ZERO_MONEY
    tot_nssf_ee = ZERO_MONEY
    tot_nssf_er = ZERO_MONEY
    tot_tos = ZERO_MONEY
    tot_net = ZERO_MONEY

    for emp in emps:
        loan = (
            await db.execute(
                select(PayLoan).where(PayLoan.employee_id == emp.id, PayLoan.status == "ACTIVE")
            )
        ).scalars().first()
        loan_ded = min(loan.monthly_installment_usd, loan.remaining_balance_usd) if loan else ZERO_MONEY

        calc = compute_cambodia_payroll_line(
            basic_salary_usd=emp.base_salary_usd,
            allowances_usd=emp.default_allowance_usd,
            loan_deduction_usd=loan_ded,
            fx_rate_usd_khr=payload.fx_rate_usd_khr,
            is_resident=emp.is_resident,
            tax_dependents=emp.tax_dependents,
            nssf_wage_floor_khr=cfg.nssf_wage_floor_khr if cfg else Decimal("600000.00"),
            nssf_wage_ceiling_khr=cfg.nssf_wage_ceiling_khr if cfg else Decimal("1500000.00"),
            nssf_occ_risk_er_pct=cfg.nssf_occ_risk_er_pct if cfg else Decimal("0.800"),
            nssf_health_er_pct=cfg.nssf_health_er_pct if cfg else Decimal("2.600"),
            nssf_pension_er_pct=cfg.nssf_pension_er_pct if cfg else Decimal("2.000"),
            nssf_pension_ee_pct=cfg.nssf_pension_ee_pct if cfg else Decimal("2.000"),
            tos_dependent_relief_khr=cfg.tos_dependent_relief_khr if cfg else Decimal("150000.00"),
            tos_non_resident_pct=cfg.tos_non_resident_pct if cfg else Decimal("20.000"),
            tos_brackets_khr=cfg.tos_brackets_khr if cfg else None,
        )

        slip = PayPayslip(
            company_id=ctx.company_id,
            payroll_run_id=run.id,
            employee_id=emp.id,
            basic_salary_usd=emp.base_salary_usd,
            allowances_usd=emp.default_allowance_usd,
            loan_deduction_usd=loan_ded,
            gross_khr=calc["gross_khr"],
            nssf_contributory_khr=calc["nssf_contributory_khr"],
            nssf_ee_khr=calc["nssf_ee_khr"],
            nssf_er_khr=calc["nssf_er_khr"],
            taxable_salary_khr=calc["taxable_salary_khr"],
            tos_khr=calc["tos_khr"],
            net_pay_khr=calc["net_pay_khr"],
            net_pay_base=calc["net_pay_base"],
            created_by=ctx.user_id,
            updated_by=ctx.user_id,
        )
        db.add(slip)
        tot_gross = round_money(tot_gross + calc["gross_usd"])
        tot_nssf_ee = round_money(tot_nssf_ee + calc["nssf_ee_base"])
        tot_nssf_er = round_money(tot_nssf_er + calc["nssf_er_base"])
        tot_tos = round_money(tot_tos + calc["tos_base"])
        tot_net = round_money(tot_net + calc["net_pay_base"])

    run.total_gross_base = tot_gross
    run.total_nssf_ee_base = tot_nssf_ee
    run.total_nssf_er_base = tot_nssf_er
    run.total_tos_base = tot_tos
    run.total_net_base = tot_net
    await db.commit()
    return {
        "id": str(run.id),
        "run_code": run.run_code,
        "total_gross_base": str(tot_gross),
        "total_nssf_ee_base": str(tot_nssf_ee),
        "total_nssf_er_base": str(tot_nssf_er),
        "total_tos_base": str(tot_tos),
        "total_net_base": str(tot_net),
        "status": run.status,
    }


@payroll_router.post("/runs/{run_id}/approve-post")
async def approve_and_post_payroll(
    run_id: uuid.UUID,
    posting_date: Optional[date] = None,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """BR-022 & Table 8.2 #11: Enforce SoD and post balanced Salaries + NSSF + ToS journal entry."""
    enforce_permission(ctx, "payroll.approve")
    run = (await db.execute(select(PayRun).where(PayRun.id == run_id, PayRun.company_id == ctx.company_id))).scalar_one_or_none()
    if not run:
        raise not_found("Payroll Run", run_id)
    if run.status != "PENDING_APPROVAL":
        raise bad_request(f"Payroll run is {run.status}; expected PENDING_APPROVAL")

    enforce_sod(run.created_by, ctx.user_id, action="approve")

    total_nssf_payable = round_money(run.total_nssf_ee_base + run.total_nssf_er_base)
    # Balance rounding adjustment into Salaries Payable so Dr == Cr to 4 decimals
    total_debits = round_money(run.total_gross_base + run.total_nssf_er_base)
    sal_payable = round_money(total_debits - run.total_tos_base - total_nssf_payable)

    je_lines = [
        JournalLineInput(account_code="6110", debit_base=run.total_gross_base, description=f"Salaries Expense {run.run_code}"),
        JournalLineInput(account_code="2151", credit_base=sal_payable, description=f"Salaries Payable {run.run_code}"),
    ]
    if run.total_nssf_er_base > ZERO_MONEY:
        je_lines.append(JournalLineInput(account_code="6120", debit_base=run.total_nssf_er_base, description=f"Employer NSSF {run.run_code}"))
    if run.total_tos_base > ZERO_MONEY:
        je_lines.append(JournalLineInput(account_code="2152", credit_base=run.total_tos_base, description=f"ToS Payable {run.run_code}"))
    if total_nssf_payable > ZERO_MONEY:
        je_lines.append(JournalLineInput(account_code="2153", credit_base=total_nssf_payable, description=f"NSSF Payable {run.run_code}"))

    je = await post_journal_entry(
        db,
        company_id=ctx.company_id,
        branch_id=run.branch_id,
        actor_id=ctx.user_id,
        posting_date=posting_date or date.today(),
        description=f"Payroll Posting {run.run_code}",
        lines=je_lines,
        source_type="PAYROLL_RUN",
        source_id=run.id,
    )
    run.approved_by = ctx.user_id
    run.journal_entry_id = je.id
    run.status = "POSTED"
    if run.total_tos_base > ZERO_MONEY:
        db.add(
            AccTaxLedgerEntry(
                company_id=ctx.company_id,
                tax_type="TOS",
                source_doc_type="PAYROLL_RUN",
                source_doc_id=run.id,
                posting_date=posting_date or date.today(),
                taxable_base=run.total_gross_base,
                tax_amount_base=run.total_tos_base,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
        )
    await db.commit()
    return {"id": str(run.id), "run_code": run.run_code, "status": "POSTED", "journal_entry_id": str(je.id)}
