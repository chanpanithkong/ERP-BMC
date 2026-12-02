import uuid
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, round_money
from app.core.deps import get_current_user
from app.core.exceptions import not_found
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.admin.service import next_document_number
from app.modules.crm.models import CrmCustomer, CrmLead
from app.modules.sales.models import SalesInvoice

router = APIRouter(prefix="/crm", tags=["M05 CRM & Customers"])


class CustomerCreate(BaseModel):
    customer_code: Optional[str] = None
    customer_type: str = "CORPORATE"
    name_en: str
    name_km: str = ""
    phone: Optional[str] = None
    email: Optional[str] = None
    telegram_id: Optional[str] = None
    vat_tin: Optional[str] = None
    address: Optional[str] = None
    payment_terms: str = "NET_30"
    credit_limit_base: Decimal = Decimal("0.0000")
    customer_tier: str = "STANDARD"


class LeadCreate(BaseModel):
    title: str
    contact_name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    source: str = "DIRECT"
    estimated_value_base: Decimal = Decimal("0.0000")


@router.get("/customers")
async def list_customers(
    search: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=25, ge=1, le=200),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "crm.view")
    stmt = select(CrmCustomer).where(CrmCustomer.company_id == ctx.company_id, CrmCustomer.deleted_at.is_(None))
    if search:
        like = f"%{search}%"
        stmt = stmt.where(
            CrmCustomer.customer_code.ilike(like)
            | CrmCustomer.name_en.ilike(like)
            | CrmCustomer.phone.ilike(like)
            | CrmCustomer.vat_tin.ilike(like)
        )
    res = await db.execute(stmt.offset((page - 1) * limit).limit(limit))
    return {
        "items": [
            {
                "id": str(c.id),
                "customer_code": c.customer_code,
                "customer_type": c.customer_type,
                "name_en": c.name_en,
                "name_km": c.name_km,
                "phone": c.phone,
                "vat_tin": c.vat_tin,
                "payment_terms": c.payment_terms,
                "credit_limit_base": str(c.credit_limit_base),
                "credit_status": c.credit_status,
                "loyalty_points": str(c.loyalty_points),
            }
            for c in res.scalars().all()
        ],
        "page": page,
        "limit": limit,
    }


@router.post("/customers", status_code=201)
async def create_customer(
    payload: CustomerCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "crm.create")
    warnings = []
    if payload.phone or payload.vat_tin:
        dup_stmt = select(CrmCustomer).where(CrmCustomer.company_id == ctx.company_id)
        if payload.phone and payload.vat_tin:
            dup_stmt = dup_stmt.where((CrmCustomer.phone == payload.phone) | (CrmCustomer.vat_tin == payload.vat_tin))
        elif payload.phone:
            dup_stmt = dup_stmt.where(CrmCustomer.phone == payload.phone)
        elif payload.vat_tin:
            dup_stmt = dup_stmt.where(CrmCustomer.vat_tin == payload.vat_tin)
        dup = (await db.execute(dup_stmt)).scalar_one_or_none()
        if dup:
            warnings.append(f"Potential duplicate customer detected: {dup.customer_code} ({dup.name_en})")

    code = payload.customer_code or await next_document_number(db, ctx.company_id, "CUST", prefix="CUST")
    cust = CrmCustomer(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        customer_code=code,
        customer_type=payload.customer_type,
        name_en=payload.name_en,
        name_km=payload.name_km,
        phone=payload.phone,
        email=payload.email,
        telegram_id=payload.telegram_id,
        vat_tin=payload.vat_tin,
        address=payload.address,
        payment_terms=payload.payment_terms,
        credit_limit_base=round_money(payload.credit_limit_base),
        customer_tier=payload.customer_tier,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(cust)
    await db.commit()
    return {"id": str(cust.id), "customer_code": cust.customer_code, "warnings": warnings}


@router.get("/customers/{customer_id}/statement")
async def customer_statement(
    customer_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "crm.view")
    cust_res = await db.execute(
        select(CrmCustomer).where(CrmCustomer.id == customer_id, CrmCustomer.company_id == ctx.company_id)
    )
    cust = cust_res.scalar_one_or_none()
    if not cust:
        raise not_found("Customer", customer_id)

    inv_res = await db.execute(
        select(SalesInvoice)
        .where(
            SalesInvoice.company_id == ctx.company_id,
            SalesInvoice.customer_id == customer_id,
            SalesInvoice.status.in_(["POSTED", "PARTIALLY_PAID", "PAID"]),
        )
        .order_by(SalesInvoice.invoice_date.asc())
    )
    invoices = inv_res.scalars().all()
    open_balance = sum((inv.balance_due_txn for inv in invoices), ZERO_MONEY)
    return {
        "customer_id": str(cust.id),
        "customer_code": cust.customer_code,
        "name_en": cust.name_en,
        "credit_limit_base": str(cust.credit_limit_base),
        "open_ar_balance": str(round_money(open_balance)),
        "invoices": [
            {
                "doc_no": inv.doc_no,
                "invoice_date": inv.invoice_date.isoformat(),
                "due_date": inv.due_date.isoformat(),
                "total_amount_txn": str(inv.total_amount_txn),
                "paid_amount_txn": str(inv.paid_amount_txn),
                "balance_due_txn": str(inv.balance_due_txn),
                "status": inv.status,
            }
            for inv in invoices
        ],
    }


@router.get("/leads")
async def list_leads(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "crm.view")
    res = await db.execute(select(CrmLead).where(CrmLead.company_id == ctx.company_id))
    return [
        {
            "id": str(l.id),
            "title": l.title,
            "contact_name": l.contact_name,
            "stage": l.stage,
            "estimated_value_base": str(l.estimated_value_base),
            "probability_pct": l.probability_pct,
        }
        for l in res.scalars().all()
    ]


@router.post("/leads", status_code=201)
async def create_lead(
    payload: LeadCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "crm.create")
    lead = CrmLead(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        title=payload.title,
        contact_name=payload.contact_name,
        phone=payload.phone,
        email=payload.email,
        source=payload.source,
        estimated_value_base=round_money(payload.estimated_value_base),
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(lead)
    await db.commit()
    return {"id": str(lead.id), "stage": lead.stage}


@router.post("/leads/{lead_id}/convert")
async def convert_lead_to_customer(
    lead_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "crm.create")
    res = await db.execute(select(CrmLead).where(CrmLead.id == lead_id, CrmLead.company_id == ctx.company_id))
    lead = res.scalar_one_or_none()
    if not lead:
        raise not_found("Lead", lead_id)
    code = await next_document_number(db, ctx.company_id, "CUST", prefix="CUST")
    cust = CrmCustomer(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        customer_code=code,
        name_en=lead.contact_name,
        phone=lead.phone,
        email=lead.email,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(cust)
    await db.flush()
    lead.stage = "WON"
    lead.probability_pct = 100
    lead.converted_customer_id = cust.id
    await db.commit()
    return {"customer_id": str(cust.id), "customer_code": cust.customer_code}
