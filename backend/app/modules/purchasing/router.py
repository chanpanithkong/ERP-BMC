import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Header
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, ZERO_QTY, convert_to_base, round_fx, round_money, round_qty
from app.core.deps import get_current_user
from app.core.exceptions import bad_request, conflict, not_found, unprocessable
from app.core.rbac import CurrentUserContext, enforce_permission, enforce_sod
from app.db.session import get_db
from app.modules.accounting.engine import JournalLineInput, post_journal_entry
from app.modules.admin.service import check_idempotency, next_document_number, save_idempotency
from app.modules.inventory.engine import receive_stock
from app.modules.accounting.models import AccTaxLedgerEntry
from app.modules.admin.service import write_audit_log
from app.modules.purchasing.models import (
    PurBillLine,
    PurGoodsReceipt,
    PurGrnLine,
    PurOrder,
    PurOrderLine,
    PurRequisition,
    PurSupplier,
    PurSupplierBill,
    PurThreeWayMatchResult,
)

router = APIRouter(prefix="/purchasing", tags=["M07 Suppliers & Purchasing (P2P)"])


class SupplierCreate(BaseModel):
    supplier_code: Optional[str] = None
    name_en: str
    name_km: str = ""
    phone: Optional[str] = None
    email: Optional[str] = None
    vat_tin: Optional[str] = None
    payment_terms: str = "NET_30"


class PurchaseLineInput(BaseModel):
    product_id: uuid.UUID
    qty: Decimal
    unit_cost_txn: Decimal
    tax_rate_pct: Decimal = Decimal("10.000")


class PurchaseOrderCreate(BaseModel):
    supplier_id: uuid.UUID
    warehouse_id: uuid.UUID
    order_date: date
    currency: str = "USD"
    fx_rate_to_base: Decimal = Decimal("1.00000000")
    lines: list[PurchaseLineInput]


class GrnLineInput(BaseModel):
    purchase_order_line_id: uuid.UUID
    qty_received: Decimal
    qty_accepted: Optional[Decimal] = None
    lot_no: Optional[str] = None
    serial_no: Optional[str] = None
    expiry_date: Optional[date] = None


class GrnCreate(BaseModel):
    purchase_order_id: uuid.UUID
    receipt_date: date
    lines: list[GrnLineInput]


class BillLineInput(BaseModel):
    product_id: Optional[uuid.UUID] = None
    purchase_order_line_id: Optional[uuid.UUID] = None
    description: str = ""
    qty: Decimal
    unit_cost_txn: Decimal
    tax_rate_pct: Decimal = Decimal("10.000")


class SupplierBillCreate(BaseModel):
    supplier_id: uuid.UUID
    purchase_order_id: Optional[uuid.UUID] = None
    grn_id: Optional[uuid.UUID] = None
    bill_date: date
    due_date: Optional[date] = None
    currency: str = "USD"
    fx_rate_to_base: Decimal = Decimal("1.00000000")
    lines: list[BillLineInput]


@router.get("/suppliers")
async def list_suppliers(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "purchasing.view")
    res = await db.execute(select(PurSupplier).where(PurSupplier.company_id == ctx.company_id))
    return [
        {
            "id": str(s.id),
            "supplier_code": s.supplier_code,
            "name_en": s.name_en,
            "name_km": s.name_km,
            "phone": s.phone,
            "vat_tin": s.vat_tin,
            "payment_terms": s.payment_terms,
        }
        for s in res.scalars().all()
    ]


@router.post("/suppliers", status_code=201)
async def create_supplier(
    payload: SupplierCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "purchasing.create")
    code = payload.supplier_code or await next_document_number(db, ctx.company_id, "SUP", prefix="SUP")
    sup = PurSupplier(
        company_id=ctx.company_id,
        supplier_code=code,
        name_en=payload.name_en,
        name_km=payload.name_km,
        phone=payload.phone,
        email=payload.email,
        vat_tin=payload.vat_tin,
        payment_terms=payload.payment_terms,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(sup)
    await db.commit()
    return {"id": str(sup.id), "supplier_code": sup.supplier_code}


@router.get("/orders")
async def list_purchase_orders(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "purchasing.view")
    stmt = select(PurOrder).where(PurOrder.company_id == ctx.company_id)
    if ctx.record_scope == "own":
        stmt = stmt.where(PurOrder.created_by == ctx.user_id)
    res = await db.execute(stmt)
    return [
        {
            "id": str(p.id),
            "doc_no": p.doc_no,
            "supplier_id": str(p.supplier_id),
            "order_date": p.order_date.isoformat(),
            "currency": p.currency,
            "total_txn": str(p.total_txn),
            "total_base": str(p.total_base),
            "status": p.status,
        }
        for p in res.scalars().all()
    ]


@router.get("/orders/{order_id}")
async def get_purchase_order(
    order_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "purchasing.view")
    po = (
        await db.execute(select(PurOrder).where(PurOrder.id == order_id, PurOrder.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not po:
        raise not_found("Purchase Order", order_id)
    lines = (await db.execute(select(PurOrderLine).where(PurOrderLine.purchase_order_id == po.id))).scalars().all()
    return {
        "id": str(po.id),
        "doc_no": po.doc_no,
        "supplier_id": str(po.supplier_id),
        "warehouse_id": str(po.warehouse_id),
        "status": po.status,
        "total_txn": str(po.total_txn),
        "lines": [
            {
                "id": str(l.id),
                "product_id": str(l.product_id),
                "qty_ordered": str(l.qty_ordered),
                "qty_received": str(l.qty_received),
                "qty_billed": str(l.qty_billed),
                "unit_cost_txn": str(l.unit_cost_txn),
            }
            for l in lines
        ],
    }


@router.post("/orders", status_code=201)
async def create_purchase_order(
    payload: PurchaseOrderCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "purchasing.create")
    doc_no = await next_document_number(db, ctx.company_id, "PO", prefix="PO", year=payload.order_date.year)
    fx = round_fx(payload.fx_rate_to_base)

    subtotal = ZERO_MONEY
    tax_total = ZERO_MONEY
    po_lines = []
    for ln in payload.lines:
        qty = round_qty(ln.qty)
        cost = round_money(ln.unit_cost_txn)
        net = round_money(qty * cost)
        tax = round_money(net * (ln.tax_rate_pct / Decimal("100")))
        line_total = round_money(net + tax)
        subtotal = round_money(subtotal + net)
        tax_total = round_money(tax_total + tax)
        po_lines.append(
            PurOrderLine(
                company_id=ctx.company_id,
                product_id=ln.product_id,
                qty_ordered=qty,
                unit_cost_txn=cost,
                tax_rate_pct=ln.tax_rate_pct,
                line_total_txn=line_total,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
        )

    grand_txn = round_money(subtotal + tax_total)
    po = PurOrder(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        doc_no=doc_no,
        supplier_id=payload.supplier_id,
        warehouse_id=payload.warehouse_id,
        order_date=payload.order_date,
        currency=payload.currency,
        fx_rate_to_base=fx,
        subtotal_txn=subtotal,
        tax_txn=tax_total,
        total_txn=grand_txn,
        total_base=convert_to_base(grand_txn, fx),
        status="PENDING_APPROVAL",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
        lines=po_lines,
    )
    db.add(po)
    await db.commit()
    return {"id": str(po.id), "doc_no": po.doc_no, "status": po.status}


@router.post("/orders/{order_id}/approve")
async def approve_purchase_order(
    order_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """BR-011 & BR-026: Approve PO with strict Segregation of Duties."""
    enforce_permission(ctx, "purchasing.approve")
    res = await db.execute(select(PurOrder).where(PurOrder.id == order_id, PurOrder.company_id == ctx.company_id))
    po = res.scalar_one_or_none()
    if not po:
        raise not_found("Purchase Order", order_id)
    if po.status != "PENDING_APPROVAL":
        raise bad_request(f"PO is {po.status}; expected PENDING_APPROVAL")
    enforce_sod(po.created_by, ctx.user_id, action="approve")
    po.status = "APPROVED"
    po.updated_by = ctx.user_id
    await db.commit()
    return {"id": str(po.id), "doc_no": po.doc_no, "status": po.status}


@router.post("/grn", status_code=201)
async def create_grn(
    payload: GrnCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "purchasing.receive")
    po_res = await db.execute(select(PurOrder).where(PurOrder.id == payload.purchase_order_id, PurOrder.company_id == ctx.company_id))
    po = po_res.scalar_one_or_none()
    if not po or po.status not in ("APPROVED", "PARTIALLY_RECEIVED"):
        raise bad_request("Purchase Order must be APPROVED before receiving goods")

    po_lines = {
        str(l.id): l
        for l in (await db.execute(select(PurOrderLine).where(PurOrderLine.purchase_order_id == po.id))).scalars().all()
    }
    grn_no = await next_document_number(db, ctx.company_id, "GRN", prefix="GRN", year=payload.receipt_date.year)

    grn_lines = []
    for ln in payload.lines:
        pol = po_lines.get(str(ln.purchase_order_line_id))
        if not pol:
            raise not_found("PurchaseOrderLine", ln.purchase_order_line_id)
        qty_rec = round_qty(ln.qty_received)
        qty_acc = round_qty(ln.qty_accepted if ln.qty_accepted is not None else qty_rec)
        qty_rej = round_qty(qty_rec - qty_acc)
        if qty_rec > round_qty(pol.qty_ordered - pol.qty_received):
            raise unprocessable("GRN quantity exceeds remaining PO quantity (BR-006)")
        unit_cost_base = convert_to_base(pol.unit_cost_txn, po.fx_rate_to_base)
        grn_lines.append(
            PurGrnLine(
                company_id=ctx.company_id,
                purchase_order_line_id=pol.id,
                product_id=pol.product_id,
                qty_received=qty_rec,
                qty_accepted=qty_acc,
                qty_rejected=qty_rej,
                unit_cost_base=unit_cost_base,
                lot_no=ln.lot_no,
                serial_no=ln.serial_no,
                expiry_date=ln.expiry_date,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
        )

    grn = PurGoodsReceipt(
        company_id=ctx.company_id,
        branch_id=po.branch_id,
        doc_no=grn_no,
        purchase_order_id=po.id,
        warehouse_id=po.warehouse_id,
        receipt_date=payload.receipt_date,
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
        lines=grn_lines,
    )
    db.add(grn)
    await db.commit()
    return {"id": str(grn.id), "doc_no": grn.doc_no}


@router.post("/grn/{grn_id}/post")
async def post_grn(
    grn_id: uuid.UUID,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Table 8.2 #6: Post GRN -> receive FIFO/WAC stock + Dr 1310 Inventory / Cr 2120 GRNI."""
    enforce_permission(ctx, "purchasing.receive")
    endpoint = f"POST:/purchasing/grn/{grn_id}/post"
    cached = await check_idempotency(db, ctx.company_id, idempotency_key, endpoint)
    if cached:
        return {**cached, "idempotency_replayed": True}

    grn = (
        await db.execute(select(PurGoodsReceipt).where(PurGoodsReceipt.id == grn_id, PurGoodsReceipt.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not grn:
        raise not_found("GRN", grn_id)
    if grn.status == "POSTED":
        raise conflict("GRN already posted")

    po = (await db.execute(select(PurOrder).where(PurOrder.id == grn.purchase_order_id))).scalar_one()
    grn_lines = (await db.execute(select(PurGrnLine).where(PurGrnLine.grn_id == grn.id))).scalars().all()

    total_inv_cost = ZERO_MONEY
    for ln in grn_lines:
        if ln.qty_accepted > ZERO_QTY:
            cost = await receive_stock(
                db,
                company_id=ctx.company_id,
                branch_id=grn.branch_id,
                warehouse_id=grn.warehouse_id,
                product_id=ln.product_id,
                actor_id=ctx.user_id,
                qty=ln.qty_accepted,
                unit_cost_base=ln.unit_cost_base,
                txn_type="GRN_IN",
                doc_type="GRN",
                doc_id=grn.id,
                doc_no=grn.doc_no,
                lot_no=ln.lot_no,
                serial_no=ln.serial_no,
                expiry_date=ln.expiry_date,
            )
            total_inv_cost = round_money(total_inv_cost + cost)
        pol = (await db.execute(select(PurOrderLine).where(PurOrderLine.id == ln.purchase_order_line_id))).scalar_one()
        pol.qty_received = round_qty(pol.qty_received + ln.qty_accepted)

    all_pol = (await db.execute(select(PurOrderLine).where(PurOrderLine.purchase_order_id == po.id))).scalars().all()
    po.status = "RECEIVED" if all(l.qty_received >= l.qty_ordered for l in all_pol) else "PARTIALLY_RECEIVED"

    je_id = None
    if total_inv_cost > ZERO_MONEY:
        je = await post_journal_entry(
            db,
            company_id=ctx.company_id,
            branch_id=grn.branch_id,
            actor_id=ctx.user_id,
            posting_date=grn.receipt_date,
            description=f"GRN Receipt {grn.doc_no}",
            lines=[
                JournalLineInput(account_code="1310", debit_base=total_inv_cost, description=f"Inventory Receipt {grn.doc_no}"),
                JournalLineInput(account_code="2120", credit_base=total_inv_cost, description=f"GRNI Clearing {grn.doc_no}"),
            ],
            source_type="GRN",
            source_id=grn.id,
        )
        je_id = je.id

    grn.total_cost_base = total_inv_cost
    grn.journal_entry_id = je_id
    grn.status = "POSTED"

    resp = {"status": "POSTED", "grn_id": str(grn.id), "doc_no": grn.doc_no, "total_cost_base": str(total_inv_cost), "journal_entry_id": str(je_id) if je_id else None}
    await save_idempotency(db, ctx.company_id, idempotency_key, endpoint, 200, resp)
    await db.commit()
    return {**resp, "idempotency_replayed": False}


@router.get("/bills")
async def list_bills(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "purchasing.view")
    res = await db.execute(select(PurSupplierBill).where(PurSupplierBill.company_id == ctx.company_id))
    return [
        {
            "id": str(b.id),
            "doc_no": b.doc_no,
            "supplier_id": str(b.supplier_id),
            "bill_date": b.bill_date.isoformat(),
            "total_amount_txn": str(b.total_amount_txn),
            "balance_due_txn": str(b.balance_due_txn),
            "match_status": b.match_status,
            "status": b.status,
        }
        for b in res.scalars().all()
    ]


@router.post("/bills", status_code=201)
async def create_supplier_bill(
    payload: SupplierBillCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "purchasing.create")
    doc_no = await next_document_number(db, ctx.company_id, "BILL", prefix="BILL", year=payload.bill_date.year)
    fx = round_fx(payload.fx_rate_to_base)

    subtotal = ZERO_MONEY
    tax_total = ZERO_MONEY
    bill_lines = []
    for ln in payload.lines:
        qty = round_qty(ln.qty)
        cost = round_money(ln.unit_cost_txn)
        net = round_money(qty * cost)
        tax = round_money(net * (ln.tax_rate_pct / Decimal("100")))
        total = round_money(net + tax)
        subtotal = round_money(subtotal + net)
        tax_total = round_money(tax_total + tax)
        bill_lines.append(
            PurBillLine(
                company_id=ctx.company_id,
                product_id=ln.product_id,
                purchase_order_line_id=ln.purchase_order_line_id,
                description=ln.description,
                qty=qty,
                unit_cost_txn=cost,
                tax_rate_pct=ln.tax_rate_pct,
                tax_amount_txn=tax,
                line_total_txn=total,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
        )

    grand_txn = round_money(subtotal + tax_total)
    bill = PurSupplierBill(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        doc_no=doc_no,
        supplier_id=payload.supplier_id,
        purchase_order_id=payload.purchase_order_id,
        grn_id=payload.grn_id,
        bill_date=payload.bill_date,
        due_date=payload.due_date or (payload.bill_date + timedelta(days=30)),
        currency=payload.currency,
        fx_rate_to_base=fx,
        subtotal_txn=subtotal,
        tax_amount_txn=tax_total,
        total_amount_txn=grand_txn,
        total_amount_base=convert_to_base(grand_txn, fx),
        paid_amount_txn=ZERO_MONEY,
        balance_due_txn=grand_txn,
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
        lines=bill_lines,
    )
    db.add(bill)
    await db.commit()
    return {"id": str(bill.id), "doc_no": bill.doc_no, "total_amount_txn": str(bill.total_amount_txn)}


@router.post("/bills/{bill_id}/post")
async def post_supplier_bill(
    bill_id: uuid.UUID,
    override_variance: bool = False,
    tolerance_pct: Decimal = Decimal("2.0"),
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """BR-012 / AC-004: 3-Way Match Gate (PO / GRN / Bill within 2% price tolerance) + Dr GRNI + VAT / Cr AP."""
    enforce_permission(ctx, "purchasing.override_match" if override_variance else "purchasing.post")
    endpoint = f"POST:/purchasing/bills/{bill_id}/post"
    if not override_variance:
        cached = await check_idempotency(db, ctx.company_id, idempotency_key, endpoint)
        if cached:
            return {**cached, "idempotency_replayed": True}
    bill = (
        await db.execute(select(PurSupplierBill).where(PurSupplierBill.id == bill_id, PurSupplierBill.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not bill:
        raise not_found("Supplier Bill", bill_id)
    if bill.status == "POSTED":
        raise conflict("Supplier Bill already posted")

    bill_lines = (await db.execute(select(PurBillLine).where(PurBillLine.bill_id == bill.id))).scalars().all()

    # Three-Way Matching when linked to PO
    if bill.purchase_order_id:
        po_lines = {
            str(l.id): l
            for l in (
                await db.execute(select(PurOrderLine).where(PurOrderLine.purchase_order_id == bill.purchase_order_id))
            ).scalars().all()
        }
        variance_detected = False
        variance_reasons = []
        for bl in bill_lines:
            if bl.purchase_order_line_id and str(bl.purchase_order_line_id) in po_lines:
                pol = po_lines[str(bl.purchase_order_line_id)]
                if bl.qty > round_qty(pol.qty_received - pol.qty_billed):
                    variance_detected = True
                    variance_reasons.append(f"Billed qty {bl.qty} > accepted unbilled GRN qty {pol.qty_received - pol.qty_billed}")
                if pol.unit_cost_txn > ZERO_MONEY:
                    diff_pct = abs(bl.unit_cost_txn - pol.unit_cost_txn) / pol.unit_cost_txn * Decimal("100")
                    if diff_pct > tolerance_pct:
                        variance_detected = True
                        variance_reasons.append(f"Unit price variance {diff_pct:.2f}% exceeds {tolerance_pct}% tolerance")

        if variance_detected and not override_variance:
            bill.match_status = "VARIANCE_HOLD"
            bill.status = "VARIANCE_HOLD"
            db.add(
                PurThreeWayMatchResult(
                    company_id=ctx.company_id,
                    bill_id=bill.id,
                    po_id=bill.purchase_order_id,
                    grn_id=bill.grn_id,
                    match_status="VARIANCE_HOLD",
                    created_by=ctx.user_id,
                    updated_by=ctx.user_id,
                )
            )
            await db.commit()
            return {
                "status": "VARIANCE_HOLD",
                "match_status": "VARIANCE_HOLD",
                "bill_id": str(bill.id),
                "reasons": variance_reasons,
            }
        bill.match_status = "OVERRIDDEN" if variance_detected else "MATCHED"
        db.add(
            PurThreeWayMatchResult(
                company_id=ctx.company_id,
                bill_id=bill.id,
                po_id=bill.purchase_order_id,
                grn_id=bill.grn_id,
                match_status=bill.match_status,
                overridden_by=ctx.user_id if variance_detected else None,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
        )
        for bl in bill_lines:
            if bl.purchase_order_line_id and str(bl.purchase_order_line_id) in po_lines:
                pol = po_lines[str(bl.purchase_order_line_id)]
                pol.qty_billed = round_qty(pol.qty_billed + bl.qty)

    ap_base = convert_to_base(bill.total_amount_txn, bill.fx_rate_to_base)
    net_base = convert_to_base(bill.subtotal_txn, bill.fx_rate_to_base)
    vat_base = round_money(ap_base - net_base)

    debit_acct = "2120" if bill.purchase_order_id else "6210"  # GRNI Clearing or Direct Expense
    je_lines = [
        JournalLineInput(account_code=debit_acct, debit_base=net_base, description=f"Supplier Bill {bill.doc_no}"),
        JournalLineInput(
            account_code="2110",
            credit_base=ap_base,
            partner_type="SUPPLIER",
            partner_id=bill.supplier_id,
            description=f"AP Bill {bill.doc_no}",
        ),
    ]
    if vat_base > ZERO_MONEY:
        je_lines.append(JournalLineInput(account_code="1250", debit_base=vat_base, description=f"Input VAT {bill.doc_no}"))
        db.add(
            AccTaxLedgerEntry(
                company_id=ctx.company_id,
                tax_type="VAT_INPUT",
                source_doc_type="SUPPLIER_BILL",
                source_doc_id=bill.id,
                posting_date=bill.bill_date,
                taxable_base=net_base,
                tax_amount_base=vat_base,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
        )

    je = await post_journal_entry(
        db,
        company_id=ctx.company_id,
        branch_id=bill.branch_id,
        actor_id=ctx.user_id,
        posting_date=bill.bill_date,
        description=f"Supplier Bill {bill.doc_no}",
        lines=je_lines,
        currency=bill.currency,
        fx_rate_to_base=bill.fx_rate_to_base,
        source_type="SUPPLIER_BILL",
        source_id=bill.id,
    )
    bill.journal_entry_id = je.id
    bill.status = "POSTED"
    resp = {"status": "POSTED", "match_status": bill.match_status, "bill_id": str(bill.id), "journal_entry_id": str(je.id)}
    await save_idempotency(db, ctx.company_id, idempotency_key, endpoint, 200, resp)
    await db.commit()
    return resp


@router.post("/bills/{bill_id}/override-match")
async def override_bill_three_way_match(
    bill_id: uuid.UUID,
    reason: str = "Finance Manager variance override",
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """SRS API-PUR: Explicit Finance Manager override for 3-way match VARIANCE_HOLD bills."""
    res = await post_supplier_bill(bill_id=bill_id, override_variance=True, idempotency_key=None, ctx=ctx, db=db)
    await write_audit_log(
        db,
        company_id=ctx.company_id,
        actor_id=ctx.user_id,
        entity_type="pur_supplier_bills",
        entity_id=bill_id,
        action="THREE_WAY_MATCH_OVERRIDE",
        before_after={"reason": reason},
    )
    await db.commit()
    return {**res, "override_reason": reason}
