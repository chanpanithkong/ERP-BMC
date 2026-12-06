"""SRS v1.0 Phase 2 Operational Workflows: CRM, Sales Returns, Purchasing RFQs/Returns/Landed Costs, and WMS."""

import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, ZERO_QTY, round_money, round_qty
from app.core.deps import get_current_user
from app.core.exceptions import bad_request, conflict, not_found
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.accounting.engine import JournalLineInput, post_journal_entry
from app.modules.admin.service import next_document_number, write_audit_log
from app.modules.crm.models import (
    CrmActivity,
    CrmCustomer,
    CrmCustomerGroup,
    CrmLoyaltyProgram,
    CrmLoyaltyTransaction,
    CrmOpportunity,
    CrmPartyAddress,
)
from app.modules.inventory.engine import issue_stock, receive_stock
from app.modules.inventory.models import (
    InvCostLayer,
    InvStockBalance,
    InvStockCount,
    InvStockCountLine,
    InvStockReservation,
    WmsBin,
    WmsPackage,
    WmsPickList,
    WmsPickListLine,
    WmsPutawayTask,
    WmsQualityInspection,
    WmsStockTransfer,
    WmsWarehouse,
)
from app.modules.manufacturing.models import MfgWorkOrder
from app.modules.mdm.models import MdmProduct
from app.modules.projects.models import PrjProject, PrjTimesheet
from app.modules.purchasing.models import (
    PurGoodsReceipt,
    PurGrnLine,
    PurLandedCostAllocation,
    PurLandedCostVoucher,
    PurOrder,
    PurOrderLine,
    PurReturn,
    PurReturnLine,
    PurRfq,
    PurRfqLine,
    PurRfqResponse,
)
from app.modules.sales.models import (
    SalesInvoice,
    SalesInvoiceLine,
    SalesQuotation,
    SalesQuotationLine,
    SalesReturn,
    SalesReturnLine,
)

crm_ops_router = APIRouter(prefix="/crm", tags=["M05 CRM Extended Workflows"])
sales_ops_router = APIRouter(prefix="/sales", tags=["M06 Sales Returns (SRS)"])
pur_ops_router = APIRouter(prefix="/purchasing", tags=["M07 Purchasing RFQs, Returns & Landed Cost"])
warehouse_router = APIRouter(prefix="/warehouse", tags=["M10 Warehouse Management"])
ops_ext_router = APIRouter(tags=["SRS v1.0 Inventory, Manufacturing & Projects Extended"])


# ---------------------------------------------------------------------------
# M05 CRM Extended Schemas & Endpoints
# ---------------------------------------------------------------------------
class CustomerGroupCreate(BaseModel):
    code: str
    name_en: str
    name_km: str = ""
    discount_pct: Decimal = Decimal("0.0000")


class PartyAddressCreate(BaseModel):
    party_type: str = "CUSTOMER"
    party_id: uuid.UUID
    address_kind: str = "BILLING"
    street: Optional[str] = None
    phum: Optional[str] = None
    sangkat: Optional[str] = None
    khan: Optional[str] = None
    province: Optional[str] = "Phnom Penh"
    phone_e164: Optional[str] = None
    is_default: bool = True


class OpportunityCreate(BaseModel):
    title: str
    lead_id: Optional[uuid.UUID] = None
    customer_id: Optional[uuid.UUID] = None
    stage: str = "QUALIFIED"
    expected_revenue_base: Decimal = Decimal("0.0000")
    probability_pct: Decimal = Decimal("50.0000")


class ActivityCreate(BaseModel):
    entity_type: str = "OPPORTUNITY"
    entity_id: uuid.UUID
    activity_type: str = "CALL"
    subject: str


class LoyaltyProgramCreate(BaseModel):
    name: str
    points_per_usd: Decimal = Decimal("1.0000")
    redeem_rate_usd_per_point: Decimal = Decimal("0.010000")


class LoyaltyAdjustReq(BaseModel):
    program_id: uuid.UUID
    customer_id: uuid.UUID
    points_delta: Decimal


@crm_ops_router.get("/groups")
async def crm_groups(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "crm.view")
    rows = (await db.execute(select(CrmCustomerGroup).where(CrmCustomerGroup.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(g.id), "code": g.code, "name_en": g.name_en, "name_km": g.name_km, "discount_pct": str(g.discount_pct)} for g in rows]


@crm_ops_router.post("/groups", status_code=201)
async def crm_create_group(payload: CustomerGroupCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "crm.create")
    g = CrmCustomerGroup(company_id=ctx.company_id, code=payload.code, name_en=payload.name_en, name_km=payload.name_km, discount_pct=payload.discount_pct, created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(g)
    await db.commit()
    return {"id": str(g.id), "code": g.code}


@crm_ops_router.get("/addresses")
async def crm_addresses(party_id: Optional[uuid.UUID] = None, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "crm.view")
    stmt = select(CrmPartyAddress).where(CrmPartyAddress.company_id == ctx.company_id)
    if party_id:
        stmt = stmt.where(CrmPartyAddress.party_id == party_id)
    rows = (await db.execute(stmt)).scalars().all()
    return [{"id": str(a.id), "party_type": a.party_type, "party_id": str(a.party_id), "phum": a.phum, "sangkat": a.sangkat, "khan": a.khan, "province": a.province, "phone_e164": a.phone_e164} for a in rows]


@crm_ops_router.post("/addresses", status_code=201)
async def crm_create_address(payload: PartyAddressCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "crm.create")
    addr = CrmPartyAddress(company_id=ctx.company_id, created_by=ctx.user_id, updated_by=ctx.user_id, **payload.model_dump())
    db.add(addr)
    await db.commit()
    return {"id": str(addr.id), "province": addr.province}


@crm_ops_router.get("/opportunities")
async def crm_opportunities(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "crm.view")
    rows = (await db.execute(select(CrmOpportunity).where(CrmOpportunity.company_id == ctx.company_id).order_by(CrmOpportunity.created_at.desc()))).scalars().all()
    return [{"id": str(o.id), "title": o.title, "customer_id": str(o.customer_id) if o.customer_id else None, "stage": o.stage, "expected_revenue_base": str(o.expected_revenue_base), "probability_pct": str(o.probability_pct)} for o in rows]


@crm_ops_router.post("/opportunities", status_code=201)
async def crm_create_opportunity(payload: OpportunityCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "crm.create")
    o = CrmOpportunity(company_id=ctx.company_id, title=payload.title, lead_id=payload.lead_id, customer_id=payload.customer_id, stage=payload.stage, expected_revenue_base=round_money(payload.expected_revenue_base), probability_pct=payload.probability_pct, created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(o)
    await db.commit()
    return {"id": str(o.id), "title": o.title, "stage": o.stage}


@crm_ops_router.post("/opportunities/{opp_id}/convert")
async def crm_convert_opportunity_to_quote(opp_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "sales.create")
    opp = (await db.execute(select(CrmOpportunity).where(CrmOpportunity.id == opp_id, CrmOpportunity.company_id == ctx.company_id))).scalar_one_or_none()
    if not opp:
        raise not_found("Opportunity", opp_id)
    cust_id = opp.customer_id
    if not cust_id:
        cust = (await db.execute(select(CrmCustomer).where(CrmCustomer.company_id == ctx.company_id).limit(1))).scalar_one_or_none()
        if not cust:
            raise bad_request("No customer available to convert opportunity")
        cust_id = cust.id
    prod = (await db.execute(select(MdmProduct).where(MdmProduct.company_id == ctx.company_id).limit(1))).scalar_one_or_none()
    if not prod:
        raise bad_request("No product available for quotation line")

    qt_no = await next_document_number(db, ctx.company_id, "QT", prefix="QT")
    today = date.today()
    amt = round_money(opp.expected_revenue_base if opp.expected_revenue_base > ZERO_MONEY else prod.sales_price)
    qt = SalesQuotation(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        doc_no=qt_no,
        customer_id=cust_id,
        quote_date=today,
        valid_until=today + timedelta(days=15),
        subtotal_txn=amt,
        tax_txn=ZERO_MONEY,
        total_txn=amt,
        total_base=amt,
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(qt)
    await db.flush()
    db.add(SalesQuotationLine(company_id=ctx.company_id, quotation_id=qt.id, product_id=prod.id, qty=Decimal("1.000000"), unit_price_txn=amt, tax_rate_pct=Decimal("0.000"), line_total_txn=amt, created_by=ctx.user_id, updated_by=ctx.user_id))
    opp.stage = "WON"
    await db.commit()
    return {"opportunity_id": str(opp.id), "quotation_id": str(qt.id), "doc_no": qt.doc_no}


@crm_ops_router.get("/activities")
async def crm_activities(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "crm.view")
    rows = (await db.execute(select(CrmActivity).where(CrmActivity.company_id == ctx.company_id).order_by(CrmActivity.created_at.desc()))).scalars().all()
    return [{"id": str(a.id), "entity_type": a.entity_type, "entity_id": str(a.entity_id), "activity_type": a.activity_type, "subject": a.subject, "completed": a.completed} for a in rows]


@crm_ops_router.post("/activities", status_code=201)
async def crm_create_activity(payload: ActivityCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "crm.create")
    a = CrmActivity(company_id=ctx.company_id, entity_type=payload.entity_type, entity_id=payload.entity_id, activity_type=payload.activity_type, subject=payload.subject, created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(a)
    await db.commit()
    return {"id": str(a.id), "subject": a.subject}


@crm_ops_router.post("/activities/{act_id}/complete")
async def crm_complete_activity(act_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "crm.update")
    a = (await db.execute(select(CrmActivity).where(CrmActivity.id == act_id, CrmActivity.company_id == ctx.company_id))).scalar_one_or_none()
    if not a:
        raise not_found("Activity", act_id)
    a.completed = True
    await db.commit()
    return {"id": str(a.id), "completed": True}


@crm_ops_router.get("/loyalty")
async def crm_loyalty(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "crm.view")
    rows = (await db.execute(select(CrmLoyaltyProgram).where(CrmLoyaltyProgram.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(l.id), "name": l.name, "points_per_usd": str(l.points_per_usd), "redeem_rate_usd_per_point": str(l.redeem_rate_usd_per_point), "is_active": l.is_active} for l in rows]


@crm_ops_router.post("/loyalty/programs", status_code=201)
async def crm_create_loyalty(payload: LoyaltyProgramCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "crm.create")
    lp = CrmLoyaltyProgram(company_id=ctx.company_id, created_by=ctx.user_id, updated_by=ctx.user_id, **payload.model_dump())
    db.add(lp)
    await db.commit()
    return {"id": str(lp.id), "name": lp.name}


@crm_ops_router.post("/loyalty/adjust", status_code=201)
async def crm_adjust_loyalty(payload: LoyaltyAdjustReq, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "crm.update")
    cust = (await db.execute(select(CrmCustomer).where(CrmCustomer.id == payload.customer_id, CrmCustomer.company_id == ctx.company_id))).scalar_one_or_none()
    if not cust:
        raise not_found("Customer", payload.customer_id)
    cust.loyalty_points = round_money(cust.loyalty_points + payload.points_delta)
    tx = CrmLoyaltyTransaction(company_id=ctx.company_id, program_id=payload.program_id, customer_id=cust.id, points_delta=payload.points_delta, source_doc_type="MANUAL", created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(tx)
    await db.commit()
    return {"customer_id": str(cust.id), "new_balance": str(cust.loyalty_points)}


# ---------------------------------------------------------------------------
# M06 Sales Returns (PR-03 + Stock Restoration)
# ---------------------------------------------------------------------------
class SalesReturnLineReq(BaseModel):
    product_id: uuid.UUID
    qty_returned: Decimal
    unit_price_txn: Decimal


class SalesReturnCreate(BaseModel):
    customer_id: uuid.UUID
    warehouse_id: uuid.UUID
    invoice_id: Optional[uuid.UUID] = None
    return_date: date
    reason: str = ""
    lines: list[SalesReturnLineReq]


@sales_ops_router.get("/returns")
async def sales_returns(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "sales.view")
    rows = (await db.execute(select(SalesReturn).where(SalesReturn.company_id == ctx.company_id).order_by(SalesReturn.return_date.desc()))).scalars().all()
    return [{"id": str(r.id), "doc_no": r.doc_no, "return_date": r.return_date.isoformat(), "reason": r.reason, "total_refund_txn": str(r.total_refund_txn), "status": r.status} for r in rows]


@sales_ops_router.post("/returns", status_code=201)
async def create_sales_return(payload: SalesReturnCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "sales.create")
    if not payload.lines:
        raise bad_request("Sales return requires at least 1 line")
    doc_no = await next_document_number(db, ctx.company_id, "SR", prefix="SR", year=payload.return_date.year)
    total = sum((round_money(ln.qty_returned * ln.unit_price_txn) for ln in payload.lines), ZERO_MONEY)
    sr = SalesReturn(company_id=ctx.company_id, branch_id=ctx.active_branch_id, doc_no=doc_no, invoice_id=payload.invoice_id, customer_id=payload.customer_id, warehouse_id=payload.warehouse_id, return_date=payload.return_date, reason=payload.reason, total_refund_txn=total, status="DRAFT", created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(sr)
    await db.flush()
    for ln in payload.lines:
        db.add(SalesReturnLine(company_id=ctx.company_id, sales_return_id=sr.id, product_id=ln.product_id, qty_returned=round_qty(ln.qty_returned), unit_price_txn=round_money(ln.unit_price_txn), line_total_txn=round_money(ln.qty_returned * ln.unit_price_txn), created_by=ctx.user_id, updated_by=ctx.user_id))
    await db.commit()
    return {"id": str(sr.id), "doc_no": sr.doc_no, "total_refund_txn": str(sr.total_refund_txn), "status": sr.status}


@sales_ops_router.post("/returns/{return_id}/post")
async def post_sales_return(return_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """SRS PR-03: Restore returned stock to warehouse and post Sales Return JE (Dr 4190 / Cr 1210, + Dr 1310 / Cr 5100)."""
    enforce_permission(ctx, "sales.post")
    sr = (await db.execute(select(SalesReturn).where(SalesReturn.id == return_id, SalesReturn.company_id == ctx.company_id))).scalar_one_or_none()
    if not sr:
        raise not_found("Sales Return", return_id)
    if sr.status != "DRAFT":
        raise conflict("Sales return already posted")
    lines = (await db.execute(select(SalesReturnLine).where(SalesReturnLine.sales_return_id == sr.id))).scalars().all()
    restored_cogs = ZERO_MONEY
    for ln in lines:
        prod = (await db.execute(select(MdmProduct).where(MdmProduct.id == ln.product_id))).scalar_one()
        cost_unit = prod.standard_cost if prod.standard_cost > ZERO_MONEY else ln.unit_price_txn
        restored_cogs = round_money(
            restored_cogs
            + await receive_stock(
                db,
                company_id=ctx.company_id,
                branch_id=ctx.active_branch_id,
                warehouse_id=sr.warehouse_id,
                product_id=ln.product_id,
                actor_id=ctx.user_id,
                qty=ln.qty_returned,
                unit_cost_base=cost_unit,
                txn_type="SALES_RETURN",
                doc_type="SALES_RETURN",
                doc_id=sr.id,
                doc_no=sr.doc_no,
            )
        )
    je_lines = [
        JournalLineInput(account_code="4190", debit_base=sr.total_refund_txn, description=f"Sales Return {sr.doc_no}"),
        JournalLineInput(account_code="1210", credit_base=sr.total_refund_txn, partner_type="CUSTOMER", partner_id=sr.customer_id),
    ]
    if restored_cogs > ZERO_MONEY:
        je_lines.extend([
            JournalLineInput(account_code="1310", debit_base=restored_cogs, description=f"Return Stock {sr.doc_no}"),
            JournalLineInput(account_code="5100", credit_base=restored_cogs, description=f"Return COGS Reversal {sr.doc_no}"),
        ])
    je = await post_journal_entry(db, company_id=ctx.company_id, branch_id=ctx.active_branch_id, actor_id=ctx.user_id, posting_date=sr.return_date, description=f"Post Sales Return {sr.doc_no}", lines=je_lines, source_type="SALES_RETURN", source_id=sr.id)
    sr.status = "POSTED"
    sr.journal_entry_id = je.id
    if sr.invoice_id:
        inv = (await db.execute(select(SalesInvoice).where(SalesInvoice.id == sr.invoice_id))).scalar_one_or_none()
        if inv:
            inv.balance_due_txn = max(ZERO_MONEY, round_money(inv.balance_due_txn - sr.total_refund_txn))
    await write_audit_log(db, company_id=ctx.company_id, actor_id=ctx.user_id, entity_type="sales_returns", entity_id=sr.id, action="POST")
    await db.commit()
    return {"id": str(sr.id), "status": sr.status, "journal_entry_id": str(je.id)}


# ---------------------------------------------------------------------------
# M07 Purchasing RFQs, Purchase Returns & Landed Cost Vouchers (PR-17)
# ---------------------------------------------------------------------------
class RfqLineInput(BaseModel):
    product_id: uuid.UUID
    qty_requested: Decimal


class RfqCreate(BaseModel):
    issue_date: date
    closing_date: Optional[date] = None
    lines: list[RfqLineInput]


class RfqResponseCreate(BaseModel):
    supplier_id: uuid.UUID
    quoted_total_base: Decimal
    lead_time_days: int = 7


class RfqAwardReq(BaseModel):
    response_id: uuid.UUID
    warehouse_id: uuid.UUID


class PurReturnLineReq(BaseModel):
    product_id: uuid.UUID
    qty_returned: Decimal
    unit_cost_base: Decimal


class PurReturnCreate(BaseModel):
    supplier_id: uuid.UUID
    warehouse_id: uuid.UUID
    return_date: date
    lines: list[PurReturnLineReq]


class LandedCostCreate(BaseModel):
    grn_id: uuid.UUID
    allocation_method: str = "BY_VALUE"
    total_landed_cost_base: Decimal


@pur_ops_router.get("/rfqs")
async def pur_rfqs(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "purchasing.view")
    rows = (await db.execute(select(PurRfq).where(PurRfq.company_id == ctx.company_id).order_by(PurRfq.issue_date.desc()))).scalars().all()
    return [{"id": str(r.id), "doc_no": r.doc_no, "issue_date": r.issue_date.isoformat(), "closing_date": r.closing_date.isoformat() if r.closing_date else None, "status": r.status} for r in rows]


@pur_ops_router.post("/rfqs", status_code=201)
async def create_rfq(payload: RfqCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "purchasing.create")
    doc_no = await next_document_number(db, ctx.company_id, "RFQ", prefix="RFQ", year=payload.issue_date.year)
    rfq = PurRfq(company_id=ctx.company_id, doc_no=doc_no, issue_date=payload.issue_date, closing_date=payload.closing_date, status="OPEN", created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(rfq)
    await db.flush()
    for ln in payload.lines:
        db.add(PurRfqLine(company_id=ctx.company_id, rfq_id=rfq.id, product_id=ln.product_id, qty_requested=round_qty(ln.qty_requested), created_by=ctx.user_id, updated_by=ctx.user_id))
    await db.commit()
    return {"id": str(rfq.id), "doc_no": rfq.doc_no, "status": rfq.status}


@pur_ops_router.post("/rfqs/{rfq_id}/responses", status_code=201)
async def add_rfq_response(rfq_id: uuid.UUID, payload: RfqResponseCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "purchasing.create")
    resp = PurRfqResponse(company_id=ctx.company_id, rfq_id=rfq_id, supplier_id=payload.supplier_id, quoted_total_base=round_money(payload.quoted_total_base), lead_time_days=payload.lead_time_days, created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(resp)
    await db.commit()
    return {"id": str(resp.id), "quoted_total_base": str(resp.quoted_total_base)}


@pur_ops_router.post("/rfqs/{rfq_id}/award")
async def award_rfq_to_po(rfq_id: uuid.UUID, payload: RfqAwardReq, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "purchasing.approve")
    rfq = (await db.execute(select(PurRfq).where(PurRfq.id == rfq_id, PurRfq.company_id == ctx.company_id))).scalar_one_or_none()
    if not rfq:
        raise not_found("RFQ", rfq_id)
    resp = (await db.execute(select(PurRfqResponse).where(PurRfqResponse.id == payload.response_id, PurRfqResponse.rfq_id == rfq.id))).scalar_one_or_none()
    if not resp:
        raise not_found("RFQ Response", payload.response_id)
    lines = (await db.execute(select(PurRfqLine).where(PurRfqLine.rfq_id == rfq.id))).scalars().all()
    if not lines:
        raise bad_request("RFQ has no lines")

    po_no = await next_document_number(db, ctx.company_id, "PO", prefix="PO")
    total_qty = sum((ln.qty_requested for ln in lines), ZERO_QTY) or Decimal("1")
    unit_cost = round_money(resp.quoted_total_base / total_qty)
    po = PurOrder(company_id=ctx.company_id, branch_id=ctx.active_branch_id, doc_no=po_no, supplier_id=resp.supplier_id, warehouse_id=payload.warehouse_id, order_date=date.today(), subtotal_txn=resp.quoted_total_base, tax_txn=ZERO_MONEY, total_txn=resp.quoted_total_base, total_base=resp.quoted_total_base, status="PENDING_APPROVAL", created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(po)
    await db.flush()
    for ln in lines:
        lt = round_money(ln.qty_requested * unit_cost)
        db.add(PurOrderLine(company_id=ctx.company_id, purchase_order_id=po.id, product_id=ln.product_id, qty_ordered=ln.qty_requested, unit_cost_txn=unit_cost, tax_rate_pct=Decimal("0.000"), line_total_txn=lt, created_by=ctx.user_id, updated_by=ctx.user_id))
    resp.is_selected = True
    rfq.status = "AWARDED"
    await db.commit()
    return {"rfq_id": str(rfq.id), "po_id": str(po.id), "po_doc_no": po.doc_no}


@pur_ops_router.get("/returns")
async def pur_returns(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "purchasing.view")
    rows = (await db.execute(select(PurReturn).where(PurReturn.company_id == ctx.company_id).order_by(PurReturn.return_date.desc()))).scalars().all()
    return [{"id": str(r.id), "doc_no": r.doc_no, "return_date": r.return_date.isoformat(), "total_amount_base": str(r.total_amount_base), "status": r.status} for r in rows]


@pur_ops_router.post("/returns", status_code=201)
async def create_pur_return(payload: PurReturnCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "purchasing.create")
    doc_no = await next_document_number(db, ctx.company_id, "PRET", prefix="PRET", year=payload.return_date.year)
    total = sum((round_money(ln.qty_returned * ln.unit_cost_base) for ln in payload.lines), ZERO_MONEY)
    pr = PurReturn(company_id=ctx.company_id, doc_no=doc_no, supplier_id=payload.supplier_id, return_date=payload.return_date, total_amount_base=total, status="DRAFT", created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(pr)
    await db.flush()
    for ln in payload.lines:
        db.add(PurReturnLine(company_id=ctx.company_id, purchase_return_id=pr.id, product_id=ln.product_id, qty_returned=round_qty(ln.qty_returned), unit_cost_base=ln.unit_cost_base, created_by=ctx.user_id, updated_by=ctx.user_id))
    await db.commit()
    return {"id": str(pr.id), "doc_no": pr.doc_no, "status": pr.status}


@pur_ops_router.post("/returns/{return_id}/post")
async def post_pur_return(return_id: uuid.UUID, warehouse_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "purchasing.post")
    pr = (await db.execute(select(PurReturn).where(PurReturn.id == return_id, PurReturn.company_id == ctx.company_id))).scalar_one_or_none()
    if not pr:
        raise not_found("Purchase Return", return_id)
    if pr.status != "DRAFT":
        raise conflict("Purchase return already posted")
    lines = (await db.execute(select(PurReturnLine).where(PurReturnLine.purchase_return_id == pr.id))).scalars().all()
    cogs_out = ZERO_MONEY
    for ln in lines:
        cogs_out = round_money(cogs_out + await issue_stock(db, company_id=ctx.company_id, branch_id=ctx.active_branch_id, warehouse_id=warehouse_id, product_id=ln.product_id, actor_id=ctx.user_id, qty=ln.qty_returned, txn_type="PURCHASE_RETURN", doc_type="PURCHASE_RETURN", doc_id=pr.id, doc_no=pr.doc_no))
    je = await post_journal_entry(db, company_id=ctx.company_id, branch_id=ctx.active_branch_id, actor_id=ctx.user_id, posting_date=pr.return_date, description=f"Purchase Return {pr.doc_no}", lines=[JournalLineInput(account_code="2110", debit_base=cogs_out, partner_type="SUPPLIER", partner_id=pr.supplier_id), JournalLineInput(account_code="1310", credit_base=cogs_out)], source_type="PURCHASE_RETURN", source_id=pr.id)
    pr.status = "POSTED"
    await db.commit()
    return {"id": str(pr.id), "status": pr.status, "journal_entry_id": str(je.id)}


@pur_ops_router.get("/landed-costs")
async def pur_landed_costs(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "purchasing.view")
    rows = (await db.execute(select(PurLandedCostVoucher).where(PurLandedCostVoucher.company_id == ctx.company_id).order_by(PurLandedCostVoucher.created_at.desc()))).scalars().all()
    return [{"id": str(v.id), "doc_no": v.doc_no, "grn_id": str(v.grn_id), "allocation_method": v.allocation_method, "total_landed_cost_base": str(v.total_landed_cost_base), "status": v.status} for v in rows]


@pur_ops_router.post("/landed-costs", status_code=201)
async def create_landed_cost(payload: LandedCostCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "purchasing.create")
    grn = (await db.execute(select(PurGoodsReceipt).where(PurGoodsReceipt.id == payload.grn_id, PurGoodsReceipt.company_id == ctx.company_id))).scalar_one_or_none()
    if not grn:
        raise not_found("GRN", payload.grn_id)
    doc_no = await next_document_number(db, ctx.company_id, "LCV", prefix="LCV")
    v = PurLandedCostVoucher(company_id=ctx.company_id, doc_no=doc_no, grn_id=grn.id, allocation_method=payload.allocation_method, total_landed_cost_base=round_money(payload.total_landed_cost_base), status="DRAFT", created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(v)
    await db.commit()
    return {"id": str(v.id), "doc_no": v.doc_no, "status": v.status}


@pur_ops_router.post("/landed-costs/{lcv_id}/post")
async def post_landed_cost(lcv_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """SRS PR-17: Allocate landed freight/duty across GRN lines into inventory valuation & post GL."""
    enforce_permission(ctx, "purchasing.post")
    v = (await db.execute(select(PurLandedCostVoucher).where(PurLandedCostVoucher.id == lcv_id, PurLandedCostVoucher.company_id == ctx.company_id))).scalar_one_or_none()
    if not v:
        raise not_found("Landed Cost Voucher", lcv_id)
    if v.status != "DRAFT":
        raise conflict("Landed cost voucher already posted")
    grn = (await db.execute(select(PurGoodsReceipt).where(PurGoodsReceipt.id == v.grn_id))).scalar_one()
    grn_lines = (await db.execute(select(PurGrnLine).where(PurGrnLine.grn_id == grn.id))).scalars().all()
    if not grn_lines:
        raise bad_request("GRN has no lines to allocate landed cost")

    weights = [ln.qty_accepted if v.allocation_method == "BY_QTY" else round_money(ln.qty_accepted * ln.unit_cost_base) for ln in grn_lines]
    total_w = sum(weights, Decimal("0")) or Decimal("1")
    allocated_sum = ZERO_MONEY
    for idx, ln in enumerate(grn_lines):
        if idx == len(grn_lines) - 1:
            alloc = round_money(v.total_landed_cost_base - allocated_sum)
        else:
            alloc = round_money(v.total_landed_cost_base * (weights[idx] / total_w))
            allocated_sum = round_money(allocated_sum + alloc)
        db.add(PurLandedCostAllocation(company_id=ctx.company_id, voucher_id=v.id, product_id=ln.product_id, allocated_cost_base=alloc, created_by=ctx.user_id, updated_by=ctx.user_id))
        bal = (await db.execute(select(InvStockBalance).where(InvStockBalance.company_id == ctx.company_id, InvStockBalance.warehouse_id == grn.warehouse_id, InvStockBalance.product_id == ln.product_id))).scalar_one_or_none()
        if bal and bal.qty_on_hand > ZERO_QTY:
            bal.wac_unit_cost = round_money(((bal.qty_on_hand * bal.wac_unit_cost) + alloc) / bal.qty_on_hand)

    je = await post_journal_entry(db, company_id=ctx.company_id, branch_id=ctx.active_branch_id, actor_id=ctx.user_id, posting_date=date.today(), description=f"Landed Cost Capitalization {v.doc_no}", lines=[JournalLineInput(account_code="1310", debit_base=v.total_landed_cost_base), JournalLineInput(account_code="2120", credit_base=v.total_landed_cost_base)], source_type="LANDED_COST", source_id=v.id)
    v.status = "POSTED"
    await db.commit()
    return {"id": str(v.id), "status": v.status, "journal_entry_id": str(je.id)}


# ---------------------------------------------------------------------------
# M10 Warehouse Operations (Inspections, Putaway, Picking, Stock Counts PR-14)
# ---------------------------------------------------------------------------
class InspectionCreate(BaseModel):
    source_type: str = "GRN"
    source_id: uuid.UUID
    product_id: uuid.UUID
    qty_inspected: Decimal
    qty_passed: Decimal
    qty_failed: Decimal = Decimal("0")


class PutawayCreate(BaseModel):
    warehouse_id: uuid.UUID
    bin_id: Optional[uuid.UUID] = None
    product_id: uuid.UUID
    qty: Decimal


class PickLineReq(BaseModel):
    product_id: uuid.UUID
    bin_id: Optional[uuid.UUID] = None
    qty_to_pick: Decimal


class PickListCreate(BaseModel):
    sales_order_id: uuid.UUID
    warehouse_id: uuid.UUID
    lines: list[PickLineReq]


class CountLineReq(BaseModel):
    product_id: uuid.UUID
    counted_qty: Decimal


class StockCountCreate(BaseModel):
    warehouse_id: uuid.UUID
    count_date: date
    lines: list[CountLineReq]


@warehouse_router.get("/warehouses")
async def wh_list(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "wms.view")
    rows = (await db.execute(select(WmsWarehouse).where(WmsWarehouse.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(w.id), "code": w.code, "name_en": w.name_en, "name_km": w.name_km} for w in rows]


@warehouse_router.get("/bins")
async def wh_bins(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "wms.view")
    rows = (await db.execute(select(WmsBin).where(WmsBin.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(b.id), "warehouse_id": str(b.warehouse_id), "code": b.code, "zone_type": b.zone_type} for b in rows]


@warehouse_router.get("/inspections")
async def wh_inspections(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "wms.view")
    rows = (await db.execute(select(WmsQualityInspection).where(WmsQualityInspection.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(i.id), "source_type": i.source_type, "qty_inspected": str(i.qty_inspected), "qty_passed": str(i.qty_passed), "qty_failed": str(i.qty_failed), "status": i.status} for i in rows]


@warehouse_router.post("/inspections", status_code=201)
async def wh_create_inspection(payload: InspectionCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "wms.create")
    status_val = "PASSED" if payload.qty_failed <= ZERO_QTY else ("FAILED" if payload.qty_passed <= ZERO_QTY else "PARTIAL_FAIL")
    qc = WmsQualityInspection(company_id=ctx.company_id, source_type=payload.source_type, source_id=payload.source_id, product_id=payload.product_id, qty_inspected=round_qty(payload.qty_inspected), qty_passed=round_qty(payload.qty_passed), qty_failed=round_qty(payload.qty_failed), status=status_val, created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(qc)
    await db.commit()
    return {"id": str(qc.id), "status": qc.status}


@warehouse_router.get("/putaway")
async def wh_putaway(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "wms.view")
    rows = (await db.execute(select(WmsPutawayTask).where(WmsPutawayTask.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(t.id), "warehouse_id": str(t.warehouse_id), "product_id": str(t.product_id), "qty": str(t.qty), "status": t.status} for t in rows]


@warehouse_router.post("/putaway", status_code=201)
async def wh_create_putaway(payload: PutawayCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "wms.create")
    t = WmsPutawayTask(company_id=ctx.company_id, warehouse_id=payload.warehouse_id, bin_id=payload.bin_id, product_id=payload.product_id, qty=round_qty(payload.qty), status="PENDING", created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(t)
    await db.commit()
    return {"id": str(t.id), "status": t.status}


@warehouse_router.post("/putaway/{task_id}/complete")
async def wh_complete_putaway(task_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "wms.update")
    t = (await db.execute(select(WmsPutawayTask).where(WmsPutawayTask.id == task_id, WmsPutawayTask.company_id == ctx.company_id))).scalar_one_or_none()
    if not t:
        raise not_found("Putaway Task", task_id)
    t.status = "COMPLETED"
    await db.commit()
    return {"id": str(t.id), "status": t.status}


@warehouse_router.get("/picking")
async def wh_picking(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "wms.view")
    rows = (await db.execute(select(WmsPickList).where(WmsPickList.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(p.id), "sales_order_id": str(p.sales_order_id), "warehouse_id": str(p.warehouse_id), "status": p.status} for p in rows]


@warehouse_router.post("/picking", status_code=201)
async def wh_create_pick(payload: PickListCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "wms.create")
    pl = WmsPickList(company_id=ctx.company_id, sales_order_id=payload.sales_order_id, warehouse_id=payload.warehouse_id, status="OPEN", created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(pl)
    await db.flush()
    for ln in payload.lines:
        db.add(WmsPickListLine(company_id=ctx.company_id, pick_list_id=pl.id, product_id=ln.product_id, bin_id=ln.bin_id, qty_to_pick=round_qty(ln.qty_to_pick), created_by=ctx.user_id, updated_by=ctx.user_id))
    await db.commit()
    return {"id": str(pl.id), "status": pl.status}


@warehouse_router.post("/picking/{pick_id}/pick")
async def wh_complete_pick(pick_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "wms.update")
    pl = (await db.execute(select(WmsPickList).where(WmsPickList.id == pick_id, WmsPickList.company_id == ctx.company_id))).scalar_one_or_none()
    if not pl:
        raise not_found("Pick List", pick_id)
    lines = (await db.execute(select(WmsPickListLine).where(WmsPickListLine.pick_list_id == pl.id))).scalars().all()
    for ln in lines:
        ln.qty_picked = ln.qty_to_pick
    pl.status = "PICKED"
    await db.commit()
    return {"id": str(pl.id), "status": pl.status}


@warehouse_router.get("/counts")
async def wh_counts(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "wms.view")
    rows = (await db.execute(select(InvStockCount).where(InvStockCount.company_id == ctx.company_id).order_by(InvStockCount.count_date.desc()))).scalars().all()
    return [{"id": str(c.id), "doc_no": c.doc_no, "warehouse_id": str(c.warehouse_id), "count_date": c.count_date.isoformat(), "status": c.status} for c in rows]


@warehouse_router.post("/counts", status_code=201)
async def wh_create_count(payload: StockCountCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "wms.create")
    doc_no = await next_document_number(db, ctx.company_id, "CNT", prefix="CNT", year=payload.count_date.year)
    cnt = InvStockCount(company_id=ctx.company_id, doc_no=doc_no, warehouse_id=payload.warehouse_id, count_date=payload.count_date, status="DRAFT", created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(cnt)
    await db.flush()
    for ln in payload.lines:
        bal = (await db.execute(select(InvStockBalance).where(InvStockBalance.company_id == ctx.company_id, InvStockBalance.warehouse_id == payload.warehouse_id, InvStockBalance.product_id == ln.product_id))).scalar_one_or_none()
        sys_qty = bal.qty_on_hand if bal else ZERO_QTY
        var = round_qty(ln.counted_qty - sys_qty)
        db.add(InvStockCountLine(company_id=ctx.company_id, stock_count_id=cnt.id, product_id=ln.product_id, system_qty=sys_qty, counted_qty=round_qty(ln.counted_qty), variance_qty=var, created_by=ctx.user_id, updated_by=ctx.user_id))
    await db.commit()
    return {"id": str(cnt.id), "doc_no": cnt.doc_no, "status": cnt.status}


@warehouse_router.post("/counts/{count_id}/post")
async def wh_post_count(count_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """SRS PR-14: Post cycle count variance to stock ledger and General Ledger."""
    enforce_permission(ctx, "inventory.create")
    cnt = (await db.execute(select(InvStockCount).where(InvStockCount.id == count_id, InvStockCount.company_id == ctx.company_id))).scalar_one_or_none()
    if not cnt:
        raise not_found("Stock Count", count_id)
    if cnt.status != "DRAFT":
        raise conflict("Stock count already posted")
    lines = (await db.execute(select(InvStockCountLine).where(InvStockCountLine.stock_count_id == cnt.id))).scalars().all()
    gain_total = ZERO_MONEY
    loss_total = ZERO_MONEY
    for ln in lines:
        if ln.variance_qty == ZERO_QTY:
            continue
        prod = (await db.execute(select(MdmProduct).where(MdmProduct.id == ln.product_id))).scalar_one()
        bal = (await db.execute(select(InvStockBalance).where(InvStockBalance.company_id == ctx.company_id, InvStockBalance.warehouse_id == cnt.warehouse_id, InvStockBalance.product_id == ln.product_id))).scalar_one_or_none()
        unit_cost = (bal.wac_unit_cost if bal and bal.wac_unit_cost > ZERO_MONEY else prod.standard_cost) or Decimal("1.0000")
        if ln.variance_qty > ZERO_QTY:
            gain_total = round_money(gain_total + await receive_stock(db, company_id=ctx.company_id, branch_id=ctx.active_branch_id, warehouse_id=cnt.warehouse_id, product_id=ln.product_id, actor_id=ctx.user_id, qty=ln.variance_qty, unit_cost_base=unit_cost, txn_type="CYCLE_COUNT_GAIN", doc_type="STOCK_COUNT", doc_id=cnt.id, doc_no=cnt.doc_no))
        else:
            loss_total = round_money(loss_total + await issue_stock(db, company_id=ctx.company_id, branch_id=ctx.active_branch_id, warehouse_id=cnt.warehouse_id, product_id=ln.product_id, actor_id=ctx.user_id, qty=abs(ln.variance_qty), txn_type="CYCLE_COUNT_LOSS", doc_type="STOCK_COUNT", doc_id=cnt.id, doc_no=cnt.doc_no))

    je_lines: list[JournalLineInput] = []
    if gain_total > ZERO_MONEY:
        je_lines.extend([JournalLineInput(account_code="1310", debit_base=gain_total), JournalLineInput(account_code="5200", credit_base=gain_total)])
    if loss_total > ZERO_MONEY:
        je_lines.extend([JournalLineInput(account_code="5200", debit_base=loss_total), JournalLineInput(account_code="1310", credit_base=loss_total)])
    if je_lines:
        await post_journal_entry(db, company_id=ctx.company_id, branch_id=ctx.active_branch_id, actor_id=ctx.user_id, posting_date=cnt.count_date, description=f"Cycle Count Variance {cnt.doc_no}", lines=je_lines, source_type="STOCK_COUNT", source_id=cnt.id)
    cnt.status = "POSTED"
    await db.commit()
    return {"id": str(cnt.id), "status": cnt.status, "gain_base": str(gain_total), "loss_base": str(loss_total)}


@warehouse_router.get("/transfers")
async def wh_transfers(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "wms.view")
    rows = (await db.execute(select(WmsStockTransfer).where(WmsStockTransfer.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(t.id), "doc_no": t.doc_no, "qty": str(t.qty), "status": t.status} for t in rows]


class PackageCreate(BaseModel):
    delivery_id: Optional[uuid.UUID] = None
    package_no: str
    weight_kg: Decimal = Decimal("1.0000")


@warehouse_router.get("/packages")
async def wh_list_packages(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "wms.view")
    rows = (await db.execute(select(WmsPackage).where(WmsPackage.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(p.id), "package_no": p.package_no, "weight_kg": str(p.weight_kg), "status": p.status} for p in rows]


@warehouse_router.post("/packages", status_code=201)
async def wh_create_package(payload: PackageCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "wms.create")
    p = WmsPackage(company_id=ctx.company_id, delivery_id=payload.delivery_id, package_no=payload.package_no, weight_kg=round_money(payload.weight_kg), status="PACKED", created_by=ctx.user_id, updated_by=ctx.user_id)
    db.add(p)
    await db.commit()
    return {"id": str(p.id), "package_no": p.package_no, "status": p.status}


@ops_ext_router.get("/inventory/lots")
async def inv_list_lots(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "inventory.view")
    rows = (
        await db.execute(
            select(InvCostLayer, MdmProduct.sku, MdmProduct.name_en)
            .join(MdmProduct, MdmProduct.id == InvCostLayer.product_id)
            .where(InvCostLayer.company_id == ctx.company_id, InvCostLayer.remaining_qty > ZERO_QTY)
            .order_by(InvCostLayer.received_at.asc())
        )
    ).all()
    return [
        {
            "id": str(layer.id),
            "sku": sku,
            "product_name": name_en,
            "lot_no": layer.lot_no or "-",
            "serial_no": layer.serial_no or "-",
            "expiry_date": layer.expiry_date.isoformat() if layer.expiry_date else None,
            "remaining_qty": str(layer.remaining_qty),
            "unit_cost_base": str(layer.unit_cost_base),
        }
        for layer, sku, name_en in rows
    ]


@ops_ext_router.get("/inventory/valuation")
async def inv_valuation_summary(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "inventory.view")
    rows = (
        await db.execute(
            select(InvStockBalance, MdmProduct.sku, MdmProduct.name_en, MdmProduct.costing_method)
            .join(MdmProduct, MdmProduct.id == InvStockBalance.product_id)
            .where(InvStockBalance.company_id == ctx.company_id)
        )
    ).all()
    open_layers = (
        await db.execute(
            select(InvCostLayer).where(
                InvCostLayer.company_id == ctx.company_id,
                InvCostLayer.remaining_qty > ZERO_QTY,
            )
        )
    ).scalars().all()
    layer_totals: dict[tuple[uuid.UUID, uuid.UUID], tuple[Decimal, Decimal]] = {}
    for ly in open_layers:
        key = (ly.warehouse_id, ly.product_id)
        prev_q, prev_v = layer_totals.get(key, (ZERO_QTY, ZERO_MONEY))
        layer_totals[key] = (
            round_qty(prev_q + ly.remaining_qty),
            round_money(prev_v + (ly.remaining_qty * ly.unit_cost_base)),
        )

    items = []
    grand_total = ZERO_MONEY
    by_method: dict[str, Decimal] = {"FIFO": ZERO_MONEY, "LIFO": ZERO_MONEY, "WAC": ZERO_MONEY, "SPECIFIC_ID": ZERO_MONEY}
    for bal, sku, name_en, method in rows:
        l_qty, l_val = layer_totals.get((bal.warehouse_id, bal.product_id), (ZERO_QTY, ZERO_MONEY))
        if method in ("FIFO", "LIFO") and l_qty > ZERO_QTY:
            val = l_val
            unit_cost = round_money(l_val / l_qty)
        else:
            unit_cost = bal.wac_unit_cost
            val = round_money(bal.qty_on_hand * bal.wac_unit_cost)
        grand_total = round_money(grand_total + val)
        by_method[method] = round_money(by_method.get(method, ZERO_MONEY) + val)
        items.append(
            {
                "sku": sku,
                "product_name": name_en,
                "costing_method": method,
                "method": method,
                "qty_on_hand": str(bal.qty_on_hand),
                "wac_unit_cost": str(unit_cost),
                "total_value_base": str(val),
            }
        )
    return {"total_valuation_base": str(grand_total), "by_method": {k: str(v) for k, v in by_method.items()}, "items": items}


@ops_ext_router.get("/inventory/reorder")
async def inv_reorder_alerts(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "inventory.view")
    rows = (
        await db.execute(
            select(MdmProduct, InvStockBalance)
            .join(InvStockBalance, InvStockBalance.product_id == MdmProduct.id)
            .where(MdmProduct.company_id == ctx.company_id)
        )
    ).all()
    alerts = []
    for p, bal in rows:
        avail = round_qty(bal.qty_on_hand - bal.qty_reserved)
        if avail <= p.reorder_point:
            alerts.append({"product_id": str(p.id), "sku": p.sku, "name_en": p.name_en, "available_qty": str(avail), "reorder_point": str(p.reorder_point), "reorder_qty": str(p.reorder_qty)})
    return alerts


@ops_ext_router.get("/inventory/reservations")
async def inv_list_reservations(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "inventory.view")
    rows = (await db.execute(select(InvStockReservation).where(InvStockReservation.company_id == ctx.company_id, InvStockReservation.status == "ACTIVE"))).scalars().all()
    return [{"id": str(r.id), "product_id": str(r.product_id), "source_type": r.source_type, "source_id": str(r.source_id), "qty_reserved": str(r.qty_reserved), "status": r.status} for r in rows]


@ops_ext_router.post("/mfg/work-orders/{wo_id}/start")
async def start_work_order(wo_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "mfg.update")
    wo = (await db.execute(select(MfgWorkOrder).where(MfgWorkOrder.id == wo_id, MfgWorkOrder.company_id == ctx.company_id))).scalar_one_or_none()
    if not wo:
        raise not_found("Work Order", wo_id)
    if wo.status != "DRAFT":
        raise conflict(f"Work order is {wo.status}")
    wo.status = "IN_PROGRESS"
    await db.commit()
    return {"id": str(wo.id), "doc_no": wo.doc_no, "status": wo.status}


@ops_ext_router.get("/projects/timesheets")
async def list_project_timesheets(project_id: Optional[uuid.UUID] = None, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "projects.view")
    stmt = select(PrjTimesheet).where(PrjTimesheet.company_id == ctx.company_id)
    if project_id:
        stmt = stmt.where(PrjTimesheet.project_id == project_id)
    rows = (await db.execute(stmt)).scalars().all()
    return [{"id": str(t.id), "project_id": str(t.project_id), "employee_id": str(t.employee_id), "work_date": t.work_date.isoformat(), "hours": str(t.hours), "hourly_bill_rate_base": str(t.hourly_bill_rate_base), "is_billable": t.is_billable, "is_billed": t.is_billed} for t in rows]


@ops_ext_router.post("/projects/{project_id}/bill", status_code=201)
async def bill_project_timesheets(project_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """SRS M12 FR-126: Convert unbilled billable project timesheets into a Sales Invoice (DRAFT)."""
    enforce_permission(ctx, "sales.create")
    prj = (await db.execute(select(PrjProject).where(PrjProject.id == project_id, PrjProject.company_id == ctx.company_id))).scalar_one_or_none()
    if not prj:
        raise not_found("Project", project_id)
    cust_id = prj.customer_id
    if not cust_id:
        cust = (await db.execute(select(CrmCustomer).where(CrmCustomer.company_id == ctx.company_id).limit(1))).scalar_one_or_none()
        if not cust:
            raise bad_request("No customer found for project billing")
        cust_id = cust.id
    sheets = (await db.execute(select(PrjTimesheet).where(PrjTimesheet.company_id == ctx.company_id, PrjTimesheet.project_id == prj.id, PrjTimesheet.is_billable.is_(True), PrjTimesheet.is_billed.is_(False)))).scalars().all()
    if not sheets:
        raise bad_request("No unbilled billable timesheets found for this project")
    prod = (await db.execute(select(MdmProduct).where(MdmProduct.company_id == ctx.company_id).limit(1))).scalar_one()

    total = ZERO_MONEY
    total_hours = ZERO_QTY
    for s in sheets:
        total = round_money(total + round_money(s.hours * s.hourly_bill_rate_base))
        total_hours = round_qty(total_hours + s.hours)
        s.is_billed = True

    doc_no = await next_document_number(db, ctx.company_id, "INV", prefix="INV")
    today = date.today()
    inv = SalesInvoice(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        doc_no=doc_no,
        customer_id=cust_id,
        invoice_date=today,
        due_date=today + timedelta(days=30),
        subtotal_txn=total,
        tax_amount_txn=ZERO_MONEY,
        total_amount_txn=total,
        total_amount_base=total,
        balance_due_txn=total,
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(inv)
    await db.flush()
    db.add(SalesInvoiceLine(company_id=ctx.company_id, invoice_id=inv.id, product_id=prod.id, description=f"Project Billing {prj.project_code} ({total_hours}h)", qty=total_hours, unit_price_txn=round_money(total / total_hours), tax_rate_pct=Decimal("0.000"), tax_amount_txn=ZERO_MONEY, line_total_txn=total, created_by=ctx.user_id, updated_by=ctx.user_id))
    await db.commit()
    return {"project_id": str(prj.id), "invoice_id": str(inv.id), "doc_no": inv.doc_no, "billed_amount_base": str(total)}
