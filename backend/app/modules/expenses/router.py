import uuid
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, convert_to_base, round_fx, round_money
from app.core.deps import get_current_user
from app.core.exceptions import bad_request, conflict, not_found
from app.core.rbac import CurrentUserContext, enforce_permission, enforce_sod
from app.db.session import get_db
from app.modules.accounting.engine import JournalLineInput, post_journal_entry
from app.modules.accounting.models import AccAccount
from app.modules.admin.service import next_document_number
from app.modules.expenses.models import ExpBudget, ExpClaim

router = APIRouter(prefix="/expenses", tags=["M20 Expenses & Budgeting"])


class BudgetCreate(BaseModel):
    name: str
    fiscal_year: int
    cost_center_id: Optional[uuid.UUID] = None
    account_id: Optional[uuid.UUID] = None
    enforcement_mode: str = "STRICT"
    budget_amount_base: Decimal


class ExpenseClaimCreate(BaseModel):
    cost_center_id: Optional[uuid.UUID] = None
    expense_account_id: uuid.UUID
    claim_date: date
    category: str
    description: str = ""
    currency: str = "USD"
    fx_rate_to_base: Decimal = Decimal("1.00000000")
    amount_txn: Decimal
    tax_txn: Decimal = Decimal("0.0000")


@router.get("/budgets")
async def list_budgets(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "expenses.view")
    res = await db.execute(select(ExpBudget).where(ExpBudget.company_id == ctx.company_id))
    return [
        {
            "id": str(b.id),
            "name": b.name,
            "fiscal_year": b.fiscal_year,
            "enforcement_mode": b.enforcement_mode,
            "budget_amount_base": str(b.budget_amount_base),
            "actual_amount_base": str(b.actual_amount_base),
        }
        for b in res.scalars().all()
    ]


@router.post("/budgets", status_code=201)
async def create_budget(payload: BudgetCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "expenses.manage")
    b = ExpBudget(
        company_id=ctx.company_id,
        name=payload.name,
        fiscal_year=payload.fiscal_year,
        cost_center_id=payload.cost_center_id,
        account_id=payload.account_id,
        enforcement_mode=payload.enforcement_mode,
        budget_amount_base=round_money(payload.budget_amount_base),
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(b)
    await db.commit()
    return {"id": str(b.id), "name": b.name}


@router.get("/claims")
async def list_claims(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "expenses.view")
    res = await db.execute(select(ExpClaim).where(ExpClaim.company_id == ctx.company_id))
    return [
        {
            "id": str(c.id),
            "doc_no": c.doc_no,
            "claim_date": c.claim_date.isoformat(),
            "category": c.category,
            "total_base": str(c.total_base),
            "status": c.status,
        }
        for c in res.scalars().all()
    ]


@router.post("/claims", status_code=201)
async def submit_expense_claim(
    payload: ExpenseClaimCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "expenses.create")
    fx = round_fx(payload.fx_rate_to_base)
    amt = round_money(payload.amount_txn)
    tax = round_money(payload.tax_txn)
    total_base = convert_to_base(amt + tax, fx)

    # Check Budget Control (BR-024)
    if payload.cost_center_id:
        b_res = await db.execute(
            select(ExpBudget).where(
                ExpBudget.company_id == ctx.company_id,
                ExpBudget.fiscal_year == payload.claim_date.year,
                ExpBudget.cost_center_id == payload.cost_center_id,
            )
        )
        budget = b_res.scalar_one_or_none()
        if budget and round_money(budget.actual_amount_base + total_base) > budget.budget_amount_base:
            if budget.enforcement_mode == "STRICT":
                raise conflict("Expense claim exceeds remaining department/cost-center budget (BR-024)")

    doc_no = await next_document_number(db, ctx.company_id, "EXP", prefix="EXP", year=payload.claim_date.year)
    claim = ExpClaim(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        doc_no=doc_no,
        cost_center_id=payload.cost_center_id,
        expense_account_id=payload.expense_account_id,
        claim_date=payload.claim_date,
        category=payload.category,
        description=payload.description,
        currency=payload.currency,
        fx_rate_to_base=fx,
        amount_txn=amt,
        tax_txn=tax,
        total_base=total_base,
        status="PENDING_APPROVAL",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(claim)
    await db.commit()
    return {"id": str(claim.id), "doc_no": claim.doc_no, "status": claim.status}


@router.post("/claims/{claim_id}/approve")
async def approve_and_post_claim(
    claim_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """BR-024, BR-026, Table 8.2 #10: Approve expense claim (SoD) and post Expense + Input VAT / Employee Payable."""
    enforce_permission(ctx, "expenses.approve")
    claim = (
        await db.execute(select(ExpClaim).where(ExpClaim.id == claim_id, ExpClaim.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not claim:
        raise not_found("Expense Claim", claim_id)
    if claim.status != "PENDING_APPROVAL":
        raise bad_request(f"Expense claim is {claim.status}")
    enforce_sod(claim.created_by, ctx.user_id, action="approve")

    exp_acct = (await db.execute(select(AccAccount).where(AccAccount.id == claim.expense_account_id))).scalar_one()
    net_base = convert_to_base(claim.amount_txn, claim.fx_rate_to_base)
    vat_base = round_money(claim.total_base - net_base)

    je_lines = [
        JournalLineInput(account_code=exp_acct.code, debit_base=net_base, cost_center_id=claim.cost_center_id, description=f"Expense {claim.doc_no}"),
        JournalLineInput(account_code="2130", credit_base=claim.total_base, description=f"Employee Payable {claim.doc_no}"),
    ]
    if vat_base > ZERO_MONEY:
        je_lines.append(JournalLineInput(account_code="1250", debit_base=vat_base, description=f"Input VAT {claim.doc_no}"))

    je = await post_journal_entry(
        db,
        company_id=ctx.company_id,
        branch_id=claim.branch_id,
        actor_id=ctx.user_id,
        posting_date=claim.claim_date,
        description=f"Expense Claim {claim.doc_no}",
        lines=je_lines,
        source_type="EXPENSE_CLAIM",
        source_id=claim.id,
    )
    if claim.cost_center_id:
        b = (
            await db.execute(
                select(ExpBudget).where(
                    ExpBudget.company_id == ctx.company_id,
                    ExpBudget.fiscal_year == claim.claim_date.year,
                    ExpBudget.cost_center_id == claim.cost_center_id,
                )
            )
        ).scalar_one_or_none()
        if b:
            b.actual_amount_base = round_money(b.actual_amount_base + claim.total_base)

    claim.approved_by = ctx.user_id
    claim.journal_entry_id = je.id
    claim.status = "POSTED"
    await db.commit()
    return {"id": str(claim.id), "doc_no": claim.doc_no, "status": "POSTED", "journal_entry_id": str(je.id)}
