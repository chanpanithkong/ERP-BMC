import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends, Header, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.bakong import build_khqr_emv_payload, check_bakong_status_by_md5, verify_bakong_webhook_signature
from app.core.config import get_settings
from app.core.decimal_utils import ZERO_MONEY, round_khr_cash, round_money, round_qty
from app.core.deps import get_current_user
from app.core.exceptions import bad_request, forbidden, not_found
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.accounting.engine import JournalLineInput, post_journal_entry
from app.modules.admin.service import next_document_number
from app.modules.inventory.engine import issue_stock
from app.modules.pos.models import PosOrder, PosOrderLine, PosShift, PosTerminal

router = APIRouter(prefix="/pos", tags=["M08 Point of Sale (KHQR & Offline Sync)"])


class TerminalCreate(BaseModel):
    code: str
    name: str
    warehouse_id: uuid.UUID


class ShiftOpenRequest(BaseModel):
    terminal_id: uuid.UUID
    opening_float_usd: Decimal = Decimal("0.0000")
    opening_float_khr: Decimal = Decimal("0.00")


class ShiftCloseRequest(BaseModel):
    counted_cash_usd: Decimal
    counted_cash_khr: Decimal


class PosLineInput(BaseModel):
    product_id: uuid.UUID
    qty: Decimal
    unit_price_usd: Decimal
    discount_pct: Decimal = Decimal("0.000")
    tax_rate_pct: Decimal = Decimal("10.000")


class PosOrderSyncItem(BaseModel):
    client_uuid: uuid.UUID
    shift_id: uuid.UUID
    customer_id: Optional[uuid.UUID] = None
    fx_rate_usd_khr: Decimal = Decimal("4050.00000000")
    paid_usd: Decimal = Decimal("0.0000")
    paid_khr: Decimal = Decimal("0.00")
    paid_khqr_usd: Decimal = Decimal("0.0000")
    khqr_md5: Optional[str] = None
    lines: list[PosLineInput]


class PosBatchSyncRequest(BaseModel):
    orders: list[PosOrderSyncItem]


@router.get("/terminals")
async def list_terminals(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "pos.view")
    res = await db.execute(select(PosTerminal).where(PosTerminal.company_id == ctx.company_id))
    return [{"id": str(t.id), "code": t.code, "name": t.name, "warehouse_id": str(t.warehouse_id)} for t in res.scalars().all()]


@router.post("/terminals", status_code=201)
async def create_terminal(payload: TerminalCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "pos.create")
    t = PosTerminal(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        code=payload.code,
        name=payload.name,
        warehouse_id=payload.warehouse_id,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(t)
    await db.commit()
    return {"id": str(t.id), "code": t.code}


@router.post("/shifts/open", status_code=201)
async def open_shift(payload: ShiftOpenRequest, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "pos.create")
    shift_no = await next_document_number(db, ctx.company_id, "POS-SHF", prefix="SHF")
    shift = PosShift(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        shift_no=shift_no,
        terminal_id=payload.terminal_id,
        cashier_id=ctx.user_id,
        opened_at=datetime.now(timezone.utc),
        opening_float_usd=round_money(payload.opening_float_usd),
        opening_float_khr=payload.opening_float_khr,
        expected_cash_usd=round_money(payload.opening_float_usd),
        expected_cash_khr=payload.opening_float_khr,
        status="OPEN",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(shift)
    await db.commit()
    return {"id": str(shift.id), "shift_no": shift.shift_no, "status": shift.status}


@router.post("/orders/sync")
async def sync_pos_orders(
    payload: PosBatchSyncRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """AC-005 / FR-085: Idempotent batch-sync of online/offline POS orders by client_uuid."""
    enforce_permission(ctx, "pos.post")
    synced = []
    for item in payload.orders:
        existing = (
            await db.execute(
                select(PosOrder).where(
                    PosOrder.company_id == ctx.company_id,
                    PosOrder.client_uuid == item.client_uuid,
                )
            )
        ).scalar_one_or_none()
        if existing:
            synced.append({"client_uuid": str(item.client_uuid), "doc_no": existing.doc_no, "deduplicated": True})
            continue

        shift = (
            await db.execute(select(PosShift).where(PosShift.id == item.shift_id, PosShift.company_id == ctx.company_id))
        ).scalar_one_or_none()
        if not shift or shift.status != "OPEN":
            raise bad_request("POS shift must be OPEN before posting sales (FR-078)")

        terminal = (await db.execute(select(PosTerminal).where(PosTerminal.id == shift.terminal_id))).scalar_one()
        doc_no = await next_document_number(db, ctx.company_id, "POS", prefix="POS")

        subtotal = ZERO_MONEY
        tax_total = ZERO_MONEY
        order_lines = []
        total_cogs = ZERO_MONEY

        pos_order = PosOrder(
            company_id=ctx.company_id,
            branch_id=shift.branch_id,
            doc_no=doc_no,
            client_uuid=item.client_uuid,
            shift_id=shift.id,
            customer_id=item.customer_id,
            fx_rate_usd_khr=item.fx_rate_usd_khr,
            subtotal_usd=ZERO_MONEY,
            tax_usd=ZERO_MONEY,
            total_usd=ZERO_MONEY,
            total_khr=Decimal("0.00"),
            paid_usd=round_money(item.paid_usd),
            paid_khr=item.paid_khr,
            paid_khqr_usd=round_money(item.paid_khqr_usd),
            khqr_md5=item.khqr_md5,
            status="POSTED",
            created_by=ctx.user_id,
            updated_by=ctx.user_id,
        )
        db.add(pos_order)
        await db.flush()

        for ln in item.lines:
            qty = round_qty(ln.qty)
            price = round_money(ln.unit_price_usd)
            net = round_money(qty * price * (Decimal("1") - ln.discount_pct / Decimal("100")))
            tax = round_money(net * (ln.tax_rate_pct / Decimal("100")))
            line_tot = round_money(net + tax)
            subtotal = round_money(subtotal + net)
            tax_total = round_money(tax_total + tax)

            cogs = await issue_stock(
                db,
                company_id=ctx.company_id,
                branch_id=shift.branch_id,
                warehouse_id=terminal.warehouse_id,
                product_id=ln.product_id,
                actor_id=ctx.user_id,
                qty=qty,
                txn_type="POS_OUT",
                doc_type="POS_ORDER",
                doc_id=pos_order.id,
                doc_no=doc_no,
            )
            total_cogs = round_money(total_cogs + cogs)
            order_lines.append(
                PosOrderLine(
                    company_id=ctx.company_id,
                    pos_order_id=pos_order.id,
                    product_id=ln.product_id,
                    qty=qty,
                    unit_price_usd=price,
                    discount_pct=ln.discount_pct,
                    tax_amount_usd=tax,
                    line_total_usd=line_tot,
                    cogs_base=cogs,
                    created_by=ctx.user_id,
                    updated_by=ctx.user_id,
                )
            )

        grand_usd = round_money(subtotal + tax_total)
        grand_khr = round_khr_cash(grand_usd * item.fx_rate_usd_khr)
        paid_khr_in_usd = round_money(item.paid_khr / item.fx_rate_usd_khr) if item.paid_khr > 0 else ZERO_MONEY
        total_tendered_usd = round_money(item.paid_usd + paid_khr_in_usd + item.paid_khqr_usd)
        change_usd = max(ZERO_MONEY, round_money(total_tendered_usd - grand_usd))

        pos_order.subtotal_usd = subtotal
        pos_order.tax_usd = tax_total
        pos_order.total_usd = grand_usd
        pos_order.total_khr = grand_khr
        pos_order.change_usd = change_usd
        for ol in order_lines:
            db.add(ol)

        # Update shift cash expectation
        shift.expected_cash_usd = round_money(shift.expected_cash_usd + item.paid_usd - change_usd)
        shift.expected_cash_khr = shift.expected_cash_khr + item.paid_khr

        # Post Cash/KHQR Sale + COGS GL entry (Table 8.2 #1 & #5)
        je_lines = [
            JournalLineInput(account_code="4100", credit_base=subtotal, description=f"POS Revenue {doc_no}"),
        ]
        cash_part = round_money(grand_usd - item.paid_khqr_usd)
        if cash_part > ZERO_MONEY:
            je_lines.append(JournalLineInput(account_code="1110", debit_base=cash_part, description=f"POS Cash {doc_no}"))
        if item.paid_khqr_usd > ZERO_MONEY:
            je_lines.append(JournalLineInput(account_code="1120", debit_base=item.paid_khqr_usd, description=f"POS KHQR {doc_no}"))
        if tax_total > ZERO_MONEY:
            je_lines.append(JournalLineInput(account_code="2210", credit_base=tax_total, description=f"POS VAT {doc_no}"))
        if total_cogs > ZERO_MONEY:
            je_lines.append(JournalLineInput(account_code="5100", debit_base=total_cogs, description=f"POS COGS {doc_no}"))
            je_lines.append(JournalLineInput(account_code="1310", credit_base=total_cogs, description=f"POS Inv {doc_no}"))

        je = await post_journal_entry(
            db,
            company_id=ctx.company_id,
            branch_id=shift.branch_id,
            actor_id=ctx.user_id,
            posting_date=date.today(),
            description=f"POS Sale {doc_no}",
            lines=je_lines,
            source_type="POS_ORDER",
            source_id=pos_order.id,
        )
        pos_order.journal_entry_id = je.id
        synced.append(
            {
                "client_uuid": str(item.client_uuid),
                "doc_no": doc_no,
                "total_usd": str(grand_usd),
                "total_khr": str(grand_khr),
                "change_usd": str(change_usd),
                "journal_entry_id": str(je.id),
                "deduplicated": False,
            }
        )
    await db.commit()
    return {"synced": synced}


@router.post("/shifts/{shift_id}/close")
async def close_shift(
    shift_id: uuid.UUID,
    payload: ShiftCloseRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "pos.post")
    shift = (
        await db.execute(select(PosShift).where(PosShift.id == shift_id, PosShift.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not shift:
        raise not_found("POS Shift", shift_id)
    shift.counted_cash_usd = round_money(payload.counted_cash_usd)
    shift.counted_cash_khr = payload.counted_cash_khr
    shift.variance_usd = round_money(shift.counted_cash_usd - shift.expected_cash_usd)
    shift.closed_at = datetime.now(timezone.utc)
    shift.status = "VARIANCE_REVIEW" if abs(shift.variance_usd) > Decimal("5.0000") else "CLOSED"
    await db.commit()
    return {"id": str(shift.id), "status": shift.status, "variance_usd": str(shift.variance_usd)}


@router.get("/shifts")
async def list_shifts(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "pos.view")
    rows = (await db.execute(select(PosShift).where(PosShift.company_id == ctx.company_id).order_by(PosShift.opened_at.desc()).limit(100))).scalars().all()
    return [
        {
            "id": str(s.id),
            "shift_no": s.shift_no,
            "opened_at": s.opened_at.isoformat(),
            "expected_cash_usd": str(s.expected_cash_usd),
            "counted_cash_usd": str(s.counted_cash_usd or ZERO_MONEY),
            "variance_usd": str(s.variance_usd or ZERO_MONEY),
            "status": s.status,
        }
        for s in rows
    ]


@router.get("/orders")
async def list_pos_orders(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "pos.view")
    rows = (await db.execute(select(PosOrder).where(PosOrder.company_id == ctx.company_id).order_by(PosOrder.created_at.desc()).limit(200))).scalars().all()
    return [
        {
            "id": str(o.id),
            "doc_no": o.doc_no,
            "total_usd": str(o.total_usd),
            "total_khr": str(o.total_khr),
            "paid_khqr_usd": str(o.paid_khqr_usd),
            "status": o.status,
            "created_at": o.created_at.isoformat(),
        }
        for o in rows
    ]


class CashMovementCreate(BaseModel):
    movement_type: str = "cash_in"  # cash_in, cash_out, bank_drop
    currency_code: str = "USD"
    amount: Decimal
    reason: str


class KhqrGenerateRequest(BaseModel):
    source_type: str = "pos_order"
    source_id: Optional[uuid.UUID] = None
    currency_code: str = "USD"
    amount: Decimal


@router.post("/shifts/{shift_id}/cash-movement", status_code=201)
async def create_pos_cash_movement(
    shift_id: uuid.UUID,
    payload: CashMovementCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "pos.post")
    from app.modules.srs_models import PosCashMovement

    shift = (await db.execute(select(PosShift).where(PosShift.id == shift_id, PosShift.company_id == ctx.company_id))).scalar_one_or_none()
    if not shift:
        raise not_found("POS Shift", shift_id)
    amt = round_money(payload.amount)
    if amt <= ZERO_MONEY:
        raise bad_request("Cash movement amount must be positive")
    mv = PosCashMovement(
        company_id=ctx.company_id,
        branch_id=shift.branch_id,
        shift_id=shift.id,
        movement_type=payload.movement_type,
        currency_code=payload.currency_code,
        amount=amt,
        reason=payload.reason,
        approved_by=ctx.user_id,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(mv)
    if payload.currency_code == "USD":
        delta = amt if payload.movement_type == "cash_in" else -amt
        shift.expected_cash_usd = round_money(shift.expected_cash_usd + delta)
    else:
        delta_khr = amt if payload.movement_type == "cash_in" else -amt
        shift.expected_cash_khr = shift.expected_cash_khr + delta_khr
    await db.commit()
    return {"id": str(mv.id), "movement_type": mv.movement_type, "amount": str(amt), "expected_cash_usd": str(shift.expected_cash_usd)}


@router.get("/shifts/{shift_id}/cash-movements")
async def list_pos_cash_movements(shift_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "pos.view")
    from app.modules.srs_models import PosCashMovement
    rows = (await db.execute(select(PosCashMovement).where(PosCashMovement.company_id == ctx.company_id, PosCashMovement.shift_id == shift_id))).scalars().all()
    return [{"id": str(r.id), "movement_type": r.movement_type, "currency_code": r.currency_code, "amount": str(r.amount), "reason": r.reason} for r in rows]


@router.get("/shifts/{shift_id}/xreport")
async def pos_shift_xreport(shift_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "pos.view")
    shift = (await db.execute(select(PosShift).where(PosShift.id == shift_id, PosShift.company_id == ctx.company_id))).scalar_one_or_none()
    if not shift:
        raise not_found("POS Shift", shift_id)
    orders = (await db.execute(select(PosOrder).where(PosOrder.company_id == ctx.company_id, PosOrder.shift_id == shift_id))).scalars().all()
    total_sales_usd = sum((o.total_usd for o in orders if o.status == "POSTED"), ZERO_MONEY)
    total_khqr_usd = sum((o.paid_khqr_usd for o in orders if o.status == "POSTED"), ZERO_MONEY)
    return {
        "report_type": "X-REPORT",
        "shift_no": shift.shift_no,
        "status": shift.status,
        "orders_count": len(orders),
        "total_sales_usd": str(round_money(total_sales_usd)),
        "total_khqr_usd": str(round_money(total_khqr_usd)),
        "expected_cash_usd": str(shift.expected_cash_usd),
        "expected_cash_khr": str(shift.expected_cash_khr),
    }


@router.post("/shifts/{shift_id}/zreport")
async def pos_shift_zreport(shift_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "pos.post")
    data = await pos_shift_xreport(shift_id=shift_id, ctx=ctx, db=db)
    data["report_type"] = "Z-REPORT"
    return data


@router.post("/orders/{order_id}/void")
async def void_pos_order(order_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "pos.post")
    order = (await db.execute(select(PosOrder).where(PosOrder.id == order_id, PosOrder.company_id == ctx.company_id))).scalar_one_or_none()
    if not order:
        raise not_found("POS Order", order_id)
    if order.status == "VOIDED":
        return {"id": str(order.id), "status": order.status}
    order.status = "VOIDED"
    await db.commit()
    return {"id": str(order.id), "doc_no": order.doc_no, "status": order.status}


@router.post("/orders/{order_id}/refund")
async def refund_pos_order(order_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "pos.post")
    order = (await db.execute(select(PosOrder).where(PosOrder.id == order_id, PosOrder.company_id == ctx.company_id))).scalar_one_or_none()
    if not order:
        raise not_found("POS Order", order_id)
    order.status = "REFUNDED"
    await db.commit()
    return {"id": str(order.id), "doc_no": order.doc_no, "status": order.status}


@router.post("/khqr/generate", status_code=201)
async def generate_khqr(payload: KhqrGenerateRequest, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "pos.create")
    from datetime import timedelta
    from app.modules.srs_models import PosKhqrTransaction

    settings = get_settings()
    bill_no = f"KHQR-{uuid.uuid4().hex[:10].upper()}"
    src_id = payload.source_id or uuid.uuid4()
    amt = round_money(payload.amount)
    qr_string, md5_hex = build_khqr_emv_payload(
        merchant_id=settings.BAKONG_MERCHANT_ID or "ictbmc@bkrt",
        merchant_name="ICT BMC CO",
        bill_number=bill_no,
        amount=amt,
        currency_code=payload.currency_code,
    )
    tx = PosKhqrTransaction(
        company_id=ctx.company_id,
        source_type=payload.source_type,
        source_id=src_id,
        bill_number=bill_no,
        currency_code=payload.currency_code,
        amount=amt,
        qr_payload=qr_string,
        md5_hash=md5_hex,
        status="pending",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(tx)
    await db.commit()
    return {"id": str(tx.id), "bill_number": tx.bill_number, "md5_hash": tx.md5_hash, "qr_payload": tx.qr_payload, "status": tx.status}


@router.get("/khqr/{khqr_id}/status")
async def khqr_status(khqr_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "pos.view")
    from app.modules.srs_models import PosKhqrTransaction

    tx = (await db.execute(select(PosKhqrTransaction).where(PosKhqrTransaction.id == khqr_id, PosKhqrTransaction.company_id == ctx.company_id))).scalar_one_or_none()
    if not tx:
        raise not_found("KHQR Transaction", khqr_id)
    if tx.status == "pending" and tx.md5_hash:
        live = await check_bakong_status_by_md5(tx.md5_hash)
        if live and live.get("responseCode") == 0:
            tx.status = "paid"
            tx.paid_at = datetime.now(timezone.utc)
            tx.external_ref = str(live.get("data", {}).get("hash") or "")[:80] or None
            await db.commit()
    return {"id": str(tx.id), "bill_number": tx.bill_number, "status": tx.status, "amount": str(tx.amount), "currency_code": tx.currency_code}


@router.post("/khqr/webhook")
async def khqr_webhook(
    request: Request,
    x_bakong_signature: str = Header(default=""),
    db: AsyncSession = Depends(get_db),
):
    """INT-02: Signed Bakong acquirer webhook confirming KHQR payment settlement."""
    from app.modules.srs_models import PosKhqrTransaction

    raw = await request.body()
    if not verify_bakong_webhook_signature(raw, x_bakong_signature):
        raise forbidden("Invalid Bakong webhook HMAC signature")
    data = await request.json()
    bill_no = data.get("bill_number")
    md5_hash = data.get("md5_hash")
    stmt = select(PosKhqrTransaction)
    if bill_no:
        stmt = stmt.where(PosKhqrTransaction.bill_number == bill_no)
    elif md5_hash:
        stmt = stmt.where(PosKhqrTransaction.md5_hash == md5_hash)
    else:
        raise bad_request("bill_number or md5_hash required")
    tx = (await db.execute(stmt)).scalar_one_or_none()
    if not tx:
        raise not_found("KHQR Transaction")
    tx.status = "paid"
    tx.paid_at = datetime.now(timezone.utc)
    tx.external_ref = str(data.get("external_ref") or "WEBHOOK")[:80]
    await db.commit()
    return {"id": str(tx.id), "bill_number": tx.bill_number, "status": tx.status}


@router.post("/khqr/{khqr_id}/cancel")
async def khqr_cancel(khqr_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "pos.update")
    from app.modules.srs_models import PosKhqrTransaction
    tx = (await db.execute(select(PosKhqrTransaction).where(PosKhqrTransaction.id == khqr_id, PosKhqrTransaction.company_id == ctx.company_id))).scalar_one_or_none()
    if not tx:
        raise not_found("KHQR Transaction", khqr_id)
    tx.status = "cancelled"
    await db.commit()
    return {"id": str(tx.id), "status": tx.status}
