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
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.accounting.engine import JournalLineInput, post_journal_entry
from app.modules.accounting.models import AccTaxLedgerEntry
from app.modules.admin.service import check_idempotency, next_document_number, save_idempotency
from app.modules.crm.models import CrmCustomer
from app.modules.inventory.engine import issue_stock, receive_stock, release_reservation, reserve_stock
from app.modules.sales.models import (
    SalesDelivery,
    SalesDeliveryLine,
    SalesInvoice,
    SalesInvoiceLine,
    SalesOrder,
    SalesOrderLine,
    SalesQuotation,
    SalesQuotationLine,
)

router = APIRouter(prefix="/sales", tags=["M06 Sales Management (O2C)"])


class LineItemInput(BaseModel):
    product_id: uuid.UUID
    qty: Decimal
    unit_price_txn: Decimal
    discount_pct: Decimal = Decimal("0.000")
    tax_rate_pct: Decimal = Decimal("10.000")


class QuotationCreate(BaseModel):
    customer_id: uuid.UUID
    quote_date: date
    valid_until: date
    currency: str = "USD"
    fx_rate_to_base: Decimal = Decimal("1.00000000")
    lines: list[LineItemInput]


class SalesOrderCreate(BaseModel):
    customer_id: uuid.UUID
    warehouse_id: uuid.UUID
    order_date: date
    currency: str = "USD"
    fx_rate_to_base: Decimal = Decimal("1.00000000")
    lines: list[LineItemInput]


class DeliveryCreate(BaseModel):
    sales_order_id: uuid.UUID
    delivery_date: date
    lines: Optional[list[dict]] = None  # [{"sales_order_line_id": UUID, "qty": Decimal}]


class InvoiceCreate(BaseModel):
    customer_id: uuid.UUID
    sales_order_id: Optional[uuid.UUID] = None
    invoice_date: date
    due_date: Optional[date] = None
    currency: str = "USD"
    fx_rate_to_base: Decimal = Decimal("1.00000000")
    lines: Optional[list[LineItemInput]] = None


def _compute_lines(lines: list[LineItemInput], fx_rate: Decimal):
    subtotal = ZERO_MONEY
    tax_total = ZERO_MONEY
    computed = []
    for ln in lines:
        qty = round_qty(ln.qty)
        price = round_money(ln.unit_price_txn)
        disc_factor = Decimal("1") - (ln.discount_pct / Decimal("100"))
        net = round_money(qty * price * disc_factor)
        tax = round_money(net * (ln.tax_rate_pct / Decimal("100")))
        line_total = round_money(net + tax)
        subtotal = round_money(subtotal + net)
        tax_total = round_money(tax_total + tax)
        computed.append((ln, qty, price, tax, line_total))
    grand_txn = round_money(subtotal + tax_total)
    grand_base = convert_to_base(grand_txn, fx_rate)
    return subtotal, tax_total, grand_txn, grand_base, computed


@router.get("/quotations")
async def list_quotations(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "sales.view")
    res = await db.execute(select(SalesQuotation).where(SalesQuotation.company_id == ctx.company_id))
    return [
        {
            "id": str(q.id),
            "doc_no": q.doc_no,
            "customer_id": str(q.customer_id),
            "quote_date": q.quote_date.isoformat(),
            "total_txn": str(q.total_txn),
            "currency": q.currency,
            "status": q.status,
        }
        for q in res.scalars().all()
    ]


@router.post("/quotations", status_code=201)
async def create_quotation(
    payload: QuotationCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "sales.create")
    doc_no = await next_document_number(db, ctx.company_id, "QT", prefix="QT", year=payload.quote_date.year)
    fx = round_fx(payload.fx_rate_to_base)
    subtotal, tax_total, grand_txn, grand_base, computed = _compute_lines(payload.lines, fx)
    qt = SalesQuotation(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        doc_no=doc_no,
        customer_id=payload.customer_id,
        quote_date=payload.quote_date,
        valid_until=payload.valid_until,
        currency=payload.currency,
        fx_rate_to_base=fx,
        subtotal_txn=subtotal,
        tax_txn=tax_total,
        total_txn=grand_txn,
        total_base=grand_base,
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
        lines=[
            SalesQuotationLine(
                company_id=ctx.company_id,
                product_id=ln.product_id,
                qty=qty,
                unit_price_txn=price,
                discount_pct=ln.discount_pct,
                tax_rate_pct=ln.tax_rate_pct,
                line_total_txn=lt,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
            for ln, qty, price, _, lt in computed
        ],
    )
    db.add(qt)
    await db.commit()
    return {"id": str(qt.id), "doc_no": qt.doc_no, "total_txn": str(qt.total_txn)}


@router.post("/quotations/{quotation_id}/convert", status_code=201)
async def convert_quotation_to_so(
    quotation_id: uuid.UUID,
    warehouse_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "sales.create")
    res = await db.execute(
        select(SalesQuotation).where(SalesQuotation.id == quotation_id, SalesQuotation.company_id == ctx.company_id)
    )
    qt = res.scalar_one_or_none()
    if not qt:
        raise not_found("Quotation", quotation_id)

    lines_res = await db.execute(select(SalesQuotationLine).where(SalesQuotationLine.quotation_id == qt.id))
    qt_lines = lines_res.scalars().all()
    so_no = await next_document_number(db, ctx.company_id, "SO", prefix="SO", year=qt.quote_date.year)
    so = SalesOrder(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        doc_no=so_no,
        quotation_id=qt.id,
        customer_id=qt.customer_id,
        warehouse_id=warehouse_id,
        order_date=date.today(),
        currency=qt.currency,
        fx_rate_to_base=qt.fx_rate_to_base,
        subtotal_txn=qt.subtotal_txn,
        tax_txn=qt.tax_txn,
        total_txn=qt.total_txn,
        total_base=qt.total_base,
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
        lines=[
            SalesOrderLine(
                company_id=ctx.company_id,
                product_id=ln.product_id,
                qty_ordered=ln.qty,
                unit_price_txn=ln.unit_price_txn,
                discount_pct=ln.discount_pct,
                tax_rate_pct=ln.tax_rate_pct,
                line_total_txn=ln.line_total_txn,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
            for ln in qt_lines
        ],
    )
    qt.status = "CONVERTED"
    db.add(so)
    await db.commit()
    return {"id": str(so.id), "doc_no": so.doc_no}


@router.get("/orders")
async def list_sales_orders(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "sales.view")
    stmt = select(SalesOrder).where(SalesOrder.company_id == ctx.company_id)
    if ctx.record_scope == "own":
        stmt = stmt.where(SalesOrder.created_by == ctx.user_id)
    res = await db.execute(stmt)
    return [
        {
            "id": str(o.id),
            "doc_no": o.doc_no,
            "customer_id": str(o.customer_id),
            "order_date": o.order_date.isoformat(),
            "currency": o.currency,
            "total_txn": str(o.total_txn),
            "total_base": str(o.total_base),
            "status": o.status,
        }
        for o in res.scalars().all()
    ]


@router.post("/orders", status_code=201)
async def create_sales_order(
    payload: SalesOrderCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "sales.create")
    doc_no = await next_document_number(db, ctx.company_id, "SO", prefix="SO", year=payload.order_date.year)
    fx = round_fx(payload.fx_rate_to_base)
    subtotal, tax_total, grand_txn, grand_base, computed = _compute_lines(payload.lines, fx)
    so = SalesOrder(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        doc_no=doc_no,
        customer_id=payload.customer_id,
        warehouse_id=payload.warehouse_id,
        order_date=payload.order_date,
        currency=payload.currency,
        fx_rate_to_base=fx,
        subtotal_txn=subtotal,
        tax_txn=tax_total,
        total_txn=grand_txn,
        total_base=grand_base,
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
        lines=[
            SalesOrderLine(
                company_id=ctx.company_id,
                product_id=ln.product_id,
                qty_ordered=qty,
                unit_price_txn=price,
                discount_pct=ln.discount_pct,
                tax_rate_pct=ln.tax_rate_pct,
                line_total_txn=lt,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
            for ln, qty, price, _, lt in computed
        ],
    )
    db.add(so)
    await db.commit()
    return {"id": str(so.id), "doc_no": so.doc_no, "total_base": str(so.total_base)}


@router.post("/orders/{order_id}/confirm")
async def confirm_sales_order(
    order_id: uuid.UUID,
    bypass_credit_check: bool = False,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """BR-003, BR-005 / AC-003: Atomic customer credit limit check + stock reservation."""
    enforce_permission(ctx, "sales.approve" if bypass_credit_check else "sales.create")
    res = await db.execute(select(SalesOrder).where(SalesOrder.id == order_id, SalesOrder.company_id == ctx.company_id))
    so = res.scalar_one_or_none()
    if not so:
        raise not_found("Sales Order", order_id)
    if so.status != "DRAFT":
        raise bad_request(f"Sales Order is {so.status}; only DRAFT can be confirmed")

    cust_res = await db.execute(select(CrmCustomer).where(CrmCustomer.id == so.customer_id))
    cust = cust_res.scalar_one()
    if cust.credit_status == "BLOCKED":
        raise conflict("Customer account is BLOCKED for credit sales (BR-003)")

    # Credit Exposure Check: Open AR + Current SO <= credit_limit_base (when limit > 0)
    if not bypass_credit_check and cust.credit_limit_base > ZERO_MONEY:
        open_inv_res = await db.execute(
            select(SalesInvoice).where(
                SalesInvoice.company_id == ctx.company_id,
                SalesInvoice.customer_id == cust.id,
                SalesInvoice.status.in_(["POSTED", "PARTIALLY_PAID"]),
            )
        )
        open_ar_base = sum(
            (convert_to_base(inv.balance_due_txn, inv.fx_rate_to_base) for inv in open_inv_res.scalars().all()),
            ZERO_MONEY,
        )
        projected = round_money(open_ar_base + so.total_base)
        if projected > cust.credit_limit_base:
            so.status = "CREDIT_HOLD"
            await db.commit()
            raise conflict(
                f"Credit limit exceeded: exposure {projected} > limit {cust.credit_limit_base} (BR-003)",
                code="ERR_STOCK_CREDIT_LOCK",
            )

    lines_res = await db.execute(select(SalesOrderLine).where(SalesOrderLine.sales_order_id == so.id))
    for ln in lines_res.scalars().all():
        await reserve_stock(
            db,
            company_id=ctx.company_id,
            branch_id=so.branch_id,
            warehouse_id=so.warehouse_id,
            product_id=ln.product_id,
            actor_id=ctx.user_id,
            qty=ln.qty_ordered,
            source_type="SALES_ORDER",
            source_id=so.id,
        )

    so.status = "CONFIRMED"
    await db.commit()
    return {"id": str(so.id), "doc_no": so.doc_no, "status": so.status}


@router.post("/orders/{order_id}/cancel")
async def cancel_sales_order(
    order_id: uuid.UUID,
    reason: str,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "sales.update")
    res = await db.execute(select(SalesOrder).where(SalesOrder.id == order_id, SalesOrder.company_id == ctx.company_id))
    so = res.scalar_one_or_none()
    if not so:
        raise not_found("Sales Order", order_id)
    if so.status in ("COMPLETED", "CANCELLED"):
        raise bad_request(f"Cannot cancel order in status {so.status}")
    await release_reservation(db, company_id=ctx.company_id, source_type="SALES_ORDER", source_id=so.id, actor_id=ctx.user_id)
    so.status = "CANCELLED"
    so.cancel_reason = reason
    await db.commit()
    return {"id": str(so.id), "status": "CANCELLED"}


@router.post("/deliveries", status_code=201)
async def create_delivery_order(
    payload: DeliveryCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "sales.deliver")
    so_res = await db.execute(
        select(SalesOrder).where(SalesOrder.id == payload.sales_order_id, SalesOrder.company_id == ctx.company_id)
    )
    so = so_res.scalar_one_or_none()
    if not so or so.status not in ("CONFIRMED", "PARTIALLY_DELIVERED"):
        raise bad_request("Sales Order must be CONFIRMED before delivery")

    so_lines = (
        await db.execute(select(SalesOrderLine).where(SalesOrderLine.sales_order_id == so.id))
    ).scalars().all()
    do_no = await next_document_number(db, ctx.company_id, "DO", prefix="DO", year=payload.delivery_date.year)

    delivery_lines = []
    if payload.lines:
        line_map = {str(l.id): l for l in so_lines}
        for item in payload.lines:
            sol = line_map.get(str(item["sales_order_line_id"]))
            if not sol:
                raise not_found("SalesOrderLine", item["sales_order_line_id"])
            qty = round_qty(item["qty"])
            if qty > round_qty(sol.qty_ordered - sol.qty_delivered):
                raise unprocessable("Delivery quantity exceeds remaining order quantity")
            delivery_lines.append(
                SalesDeliveryLine(
                    company_id=ctx.company_id,
                    sales_order_line_id=sol.id,
                    product_id=sol.product_id,
                    qty_delivered=qty,
                    created_by=ctx.user_id,
                    updated_by=ctx.user_id,
                )
            )
    else:
        for sol in so_lines:
            rem = round_qty(sol.qty_ordered - sol.qty_delivered)
            if rem > ZERO_QTY:
                delivery_lines.append(
                    SalesDeliveryLine(
                        company_id=ctx.company_id,
                        sales_order_line_id=sol.id,
                        product_id=sol.product_id,
                        qty_delivered=rem,
                        created_by=ctx.user_id,
                        updated_by=ctx.user_id,
                    )
                )

    do = SalesDelivery(
        company_id=ctx.company_id,
        branch_id=so.branch_id,
        doc_no=do_no,
        sales_order_id=so.id,
        warehouse_id=so.warehouse_id,
        delivery_date=payload.delivery_date,
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
        lines=delivery_lines,
    )
    db.add(do)
    await db.commit()
    return {"id": str(do.id), "doc_no": do.doc_no}


@router.post("/deliveries/{delivery_id}/post")
async def post_delivery_order(
    delivery_id: uuid.UUID,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Table 8.2 #5: Deduct FIFO/WAC stock and post Dr 5100 COGS / Cr 1310 Inventory."""
    enforce_permission(ctx, "sales.post")
    cached = await check_idempotency(db, ctx.company_id, idempotency_key, f"POST:/sales/deliveries/{delivery_id}/post")
    if cached:
        return {**cached, "idempotency_replayed": True}

    res = await db.execute(
        select(SalesDelivery).where(SalesDelivery.id == delivery_id, SalesDelivery.company_id == ctx.company_id)
    )
    do = res.scalar_one_or_none()
    if not do:
        raise not_found("Delivery Order", delivery_id)
    if do.status == "POSTED":
        raise conflict("Delivery Order already posted")

    so = (await db.execute(select(SalesOrder).where(SalesOrder.id == do.sales_order_id))).scalar_one()
    do_lines = (await db.execute(select(SalesDeliveryLine).where(SalesDeliveryLine.delivery_id == do.id))).scalars().all()

    total_cogs = ZERO_MONEY
    for ln in do_lines:
        cogs = await issue_stock(
            db,
            company_id=ctx.company_id,
            branch_id=do.branch_id,
            warehouse_id=do.warehouse_id,
            product_id=ln.product_id,
            actor_id=ctx.user_id,
            qty=ln.qty_delivered,
            txn_type="DO_OUT",
            doc_type="DELIVERY_ORDER",
            doc_id=do.id,
            doc_no=do.doc_no,
            consume_reservation_source_id=so.id,
        )
        ln.cogs_unit_base = round_money(cogs / ln.qty_delivered) if ln.qty_delivered > ZERO_QTY else ZERO_MONEY
        total_cogs = round_money(total_cogs + cogs)

        sol = (await db.execute(select(SalesOrderLine).where(SalesOrderLine.id == ln.sales_order_line_id))).scalar_one()
        sol.qty_delivered = round_qty(sol.qty_delivered + ln.qty_delivered)

    all_sol = (await db.execute(select(SalesOrderLine).where(SalesOrderLine.sales_order_id == so.id))).scalars().all()
    so.status = "DELIVERED" if all(l.qty_delivered >= l.qty_ordered for l in all_sol) else "PARTIALLY_DELIVERED"

    je_id = None
    if total_cogs > ZERO_MONEY:
        je = await post_journal_entry(
            db,
            company_id=ctx.company_id,
            branch_id=do.branch_id,
            actor_id=ctx.user_id,
            posting_date=do.delivery_date,
            description=f"COGS for Delivery {do.doc_no}",
            lines=[
                JournalLineInput(account_code="5100", debit_base=total_cogs, description=f"COGS {do.doc_no}"),
                JournalLineInput(account_code="1310", credit_base=total_cogs, description=f"Inventory Issue {do.doc_no}"),
            ],
            source_type="DELIVERY_ORDER",
            source_id=do.id,
        )
        je_id = je.id

    do.total_cogs_base = total_cogs
    do.journal_entry_id = je_id
    do.status = "POSTED"
    resp = {"status": "POSTED", "delivery_id": str(do.id), "doc_no": do.doc_no, "total_cogs_base": str(total_cogs), "journal_entry_id": str(je_id) if je_id else None}
    await save_idempotency(db, ctx.company_id, idempotency_key, f"POST:/sales/deliveries/{delivery_id}/post", 200, resp)
    await db.commit()
    return {**resp, "idempotency_replayed": False}


@router.get("/invoices")
async def list_invoices(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "sales.view")
    res = await db.execute(select(SalesInvoice).where(SalesInvoice.company_id == ctx.company_id))
    return [
        {
            "id": str(i.id),
            "doc_no": i.doc_no,
            "invoice_type": i.invoice_type,
            "customer_id": str(i.customer_id),
            "invoice_date": i.invoice_date.isoformat(),
            "currency": i.currency,
            "total_amount_txn": str(i.total_amount_txn),
            "balance_due_txn": str(i.balance_due_txn),
            "status": i.status,
        }
        for i in res.scalars().all()
    ]


@router.post("/invoices", status_code=201)
async def create_invoice(
    payload: InvoiceCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "sales.create")
    doc_no = await next_document_number(db, ctx.company_id, "INV", prefix="INV", year=payload.invoice_date.year)
    fx = round_fx(payload.fx_rate_to_base)

    lines_input = payload.lines
    if not lines_input and payload.sales_order_id:
        sol_res = await db.execute(select(SalesOrderLine).where(SalesOrderLine.sales_order_id == payload.sales_order_id))
        lines_input = [
            LineItemInput(
                product_id=s.product_id,
                qty=s.qty_ordered,
                unit_price_txn=s.unit_price_txn,
                discount_pct=s.discount_pct,
                tax_rate_pct=s.tax_rate_pct,
            )
            for s in sol_res.scalars().all()
        ]
    if not lines_input:
        raise bad_request("Invoice must contain lines or reference a Sales Order")

    subtotal, tax_total, grand_txn, grand_base, computed = _compute_lines(lines_input, fx)
    inv = SalesInvoice(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        doc_no=doc_no,
        invoice_type="TAX_INVOICE",
        sales_order_id=payload.sales_order_id,
        customer_id=payload.customer_id,
        invoice_date=payload.invoice_date,
        due_date=payload.due_date or (payload.invoice_date + timedelta(days=30)),
        currency=payload.currency,
        fx_rate_to_base=fx,
        subtotal_txn=subtotal,
        tax_amount_txn=tax_total,
        total_amount_txn=grand_txn,
        total_amount_base=grand_base,
        paid_amount_txn=ZERO_MONEY,
        balance_due_txn=grand_txn,
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
        lines=[
            SalesInvoiceLine(
                company_id=ctx.company_id,
                product_id=ln.product_id,
                qty=qty,
                unit_price_txn=price,
                tax_rate_pct=ln.tax_rate_pct,
                tax_amount_txn=tax,
                line_total_txn=lt,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
            for ln, qty, price, tax, lt in computed
        ],
    )
    db.add(inv)
    await db.commit()
    return {"id": str(inv.id), "doc_no": inv.doc_no, "total_amount_txn": str(inv.total_amount_txn)}


@router.post("/invoices/{invoice_id}/post")
async def post_sales_invoice(
    invoice_id: uuid.UUID,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Table 8.2 #2: Post Tax Invoice (Dr 1210 AR / Cr 4100 Sales Revenue + Cr 2210 Output VAT)."""
    enforce_permission(ctx, "sales.post")
    enforce_permission(ctx, "accounting.post")
    endpoint = f"POST:/sales/invoices/{invoice_id}/post"
    cached = await check_idempotency(db, ctx.company_id, idempotency_key, endpoint)
    if cached:
        return {**cached, "idempotency_replayed": True}

    res = await db.execute(select(SalesInvoice).where(SalesInvoice.id == invoice_id, SalesInvoice.company_id == ctx.company_id))
    inv = res.scalar_one_or_none()
    if not inv:
        raise not_found("Sales Invoice", invoice_id)
    if inv.status != "DRAFT":
        raise conflict("Invoice already posted or cancelled")

    ar_base = convert_to_base(inv.total_amount_txn, inv.fx_rate_to_base)
    rev_base = convert_to_base(inv.subtotal_txn, inv.fx_rate_to_base)
    vat_base = round_money(ar_base - rev_base)

    je_lines = [
        JournalLineInput(
            account_code="1210",
            debit_base=ar_base,
            partner_type="CUSTOMER",
            partner_id=inv.customer_id,
            description=f"AR Invoice {inv.doc_no}",
        ),
        JournalLineInput(account_code="4100", credit_base=rev_base, description=f"Sales Revenue {inv.doc_no}"),
    ]
    if vat_base > ZERO_MONEY:
        je_lines.append(JournalLineInput(account_code="2210", credit_base=vat_base, description=f"Output VAT {inv.doc_no}"))

    je = await post_journal_entry(
        db,
        company_id=ctx.company_id,
        branch_id=inv.branch_id,
        actor_id=ctx.user_id,
        posting_date=inv.invoice_date,
        description=f"Tax Invoice {inv.doc_no}",
        lines=je_lines,
        currency=inv.currency,
        fx_rate_to_base=inv.fx_rate_to_base,
        source_type="SALES_INVOICE",
        source_id=inv.id,
    )
    inv.journal_entry_id = je.id
    inv.status = "POSTED"
    if vat_base > ZERO_MONEY:
        db.add(
            AccTaxLedgerEntry(
                company_id=ctx.company_id,
                tax_type="VAT_OUTPUT",
                source_doc_type="SALES_INVOICE",
                source_doc_id=inv.id,
                posting_date=inv.invoice_date,
                taxable_base=rev_base,
                tax_amount_base=vat_base,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
        )

    resp = {
        "status": "POSTED",
        "invoice_id": str(inv.id),
        "doc_no": inv.doc_no,
        "journal_entry_id": str(je.id),
        "total_base_amount": str(ar_base),
        "balanced": True,
    }
    await save_idempotency(db, ctx.company_id, idempotency_key, endpoint, 200, resp)
    await db.commit()
    return {**resp, "idempotency_replayed": False}


@router.post("/invoices/{invoice_id}/credit-note", status_code=201)
async def create_and_post_credit_note(
    invoice_id: uuid.UUID,
    warehouse_id: Optional[uuid.UUID] = None,
    return_date: Optional[date] = None,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """BR-017 / Table 8.2 #4: Sales Return & Credit Note reversing Revenue, Output VAT, and AR."""
    enforce_permission(ctx, "sales.post")
    res = await db.execute(select(SalesInvoice).where(SalesInvoice.id == invoice_id, SalesInvoice.company_id == ctx.company_id))
    orig = res.scalar_one_or_none()
    if not orig or orig.status not in ("POSTED", "PARTIALLY_PAID", "PAID"):
        raise bad_request("Original invoice must be posted before issuing Credit Note")

    cn_date = return_date or date.today()
    cn_no = await next_document_number(db, ctx.company_id, "CN", prefix="CN", year=cn_date.year)
    cn = SalesInvoice(
        company_id=ctx.company_id,
        branch_id=orig.branch_id,
        doc_no=cn_no,
        invoice_type="CREDIT_NOTE",
        related_invoice_id=orig.id,
        customer_id=orig.customer_id,
        invoice_date=cn_date,
        due_date=cn_date,
        currency=orig.currency,
        fx_rate_to_base=orig.fx_rate_to_base,
        subtotal_txn=orig.subtotal_txn,
        tax_amount_txn=orig.tax_amount_txn,
        total_amount_txn=orig.total_amount_txn,
        total_amount_base=orig.total_amount_base,
        paid_amount_txn=orig.total_amount_txn,
        balance_due_txn=ZERO_MONEY,
        status="POSTED",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(cn)
    await db.flush()

    ar_base = convert_to_base(orig.total_amount_txn, orig.fx_rate_to_base)
    rev_base = convert_to_base(orig.subtotal_txn, orig.fx_rate_to_base)
    vat_base = round_money(ar_base - rev_base)

    je_lines = [
        JournalLineInput(account_code="4190", debit_base=rev_base, description=f"Sales Return {cn_no}"),
        JournalLineInput(account_code="1210", credit_base=ar_base, partner_type="CUSTOMER", partner_id=orig.customer_id, description=f"AR Credit {cn_no}"),
    ]
    if vat_base > ZERO_MONEY:
        je_lines.append(JournalLineInput(account_code="2210", debit_base=vat_base, description=f"Output VAT Reversal {cn_no}"))

    je = await post_journal_entry(
        db,
        company_id=ctx.company_id,
        branch_id=orig.branch_id,
        actor_id=ctx.user_id,
        posting_date=cn_date,
        description=f"Credit Note {cn_no} for {orig.doc_no}",
        lines=je_lines,
        currency=orig.currency,
        fx_rate_to_base=orig.fx_rate_to_base,
        source_type="CREDIT_NOTE",
        source_id=cn.id,
    )
    cn.journal_entry_id = je.id

    if orig.balance_due_txn >= orig.total_amount_txn:
        orig.balance_due_txn = ZERO_MONEY
        orig.paid_amount_txn = orig.total_amount_txn
        orig.status = "PAID"

    if warehouse_id:
        inv_lines = (await db.execute(select(SalesInvoiceLine).where(SalesInvoiceLine.invoice_id == orig.id))).scalars().all()
        for ln in inv_lines:
            await receive_stock(
                db,
                company_id=ctx.company_id,
                branch_id=orig.branch_id,
                warehouse_id=warehouse_id,
                product_id=ln.product_id,
                actor_id=ctx.user_id,
                qty=ln.qty,
                unit_cost_base=ln.unit_price_txn,
                txn_type="SR_IN",
                doc_type="CREDIT_NOTE",
                doc_id=cn.id,
                doc_no=cn_no,
            )

    await db.commit()
    return {"id": str(cn.id), "doc_no": cn_no, "journal_entry_id": str(je.id)}
