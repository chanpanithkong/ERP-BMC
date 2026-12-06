import uuid
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, ZERO_QTY, round_money, round_qty, to_decimal
from app.core.exceptions import conflict, not_found
from app.modules.inventory.models import (
    InvCostLayer,
    InvStockBalance,
    InvStockLedger,
    InvStockReservation,
)
from app.modules.mdm.models import MdmProduct
from app.modules.org.models import OrgCompany


async def _get_or_lock_balance(
    db: AsyncSession,
    company_id: uuid.UUID,
    warehouse_id: uuid.UUID,
    product_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> InvStockBalance:
    """CON-03 / BR-007: Acquire SELECT ... FOR UPDATE row-level lock on stock balance."""
    stmt = (
        select(InvStockBalance)
        .where(
            InvStockBalance.company_id == company_id,
            InvStockBalance.warehouse_id == warehouse_id,
            InvStockBalance.product_id == product_id,
        )
        .with_for_update()
    )
    res = await db.execute(stmt)
    bal = res.scalar_one_or_none()
    if not bal:
        bal = InvStockBalance(
            company_id=company_id,
            warehouse_id=warehouse_id,
            product_id=product_id,
            qty_on_hand=ZERO_QTY,
            qty_reserved=ZERO_QTY,
            wac_unit_cost=ZERO_MONEY,
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.add(bal)
        await db.flush()
    return bal


async def receive_stock(
    db: AsyncSession,
    *,
    company_id: uuid.UUID,
    branch_id: Optional[uuid.UUID],
    warehouse_id: uuid.UUID,
    product_id: uuid.UUID,
    actor_id: uuid.UUID,
    qty: Decimal,
    unit_cost_base: Decimal,
    txn_type: str,
    doc_type: str,
    doc_id: uuid.UUID,
    doc_no: str,
    lot_no: Optional[str] = None,
    serial_no: Optional[str] = None,
    expiry_date: Optional[date] = None,
) -> Decimal:
    """BR-008, BR-009: Receive stock, create FIFO layer, recalculate WAC, append immutable stock ledger."""
    qty_in = round_qty(to_decimal(qty))
    unit_cost = round_money(to_decimal(unit_cost_base))
    if qty_in <= ZERO_QTY:
        raise ValueError("Inbound quantity must be positive")

    prod_res = await db.execute(select(MdmProduct).where(MdmProduct.id == product_id, MdmProduct.company_id == company_id))
    product = prod_res.scalar_one_or_none()
    if not product:
        raise not_found("Product", product_id)
    if product.item_type == "SERVICE":
        return ZERO_MONEY

    bal = await _get_or_lock_balance(db, company_id, warehouse_id, product_id, actor_id)

    old_qty = bal.qty_on_hand
    old_wac = bal.wac_unit_cost
    new_qty = round_qty(old_qty + qty_in)
    new_wac = round_money(((old_qty * old_wac) + (qty_in * unit_cost)) / new_qty)

    bal.qty_on_hand = new_qty
    bal.wac_unit_cost = new_wac
    bal.updated_by = actor_id

    now = datetime.now(timezone.utc)
    layer = InvCostLayer(
        company_id=company_id,
        branch_id=branch_id,
        warehouse_id=warehouse_id,
        product_id=product_id,
        source_type=doc_type,
        source_id=doc_id,
        lot_no=lot_no,
        serial_no=serial_no,
        expiry_date=expiry_date,
        original_qty=qty_in,
        remaining_qty=qty_in,
        unit_cost_base=unit_cost,
        received_at=now,
        created_by=actor_id,
        updated_by=actor_id,
    )
    db.add(layer)

    total_cost = round_money(qty_in * unit_cost)
    ledger = InvStockLedger(
        company_id=company_id,
        branch_id=branch_id,
        warehouse_id=warehouse_id,
        product_id=product_id,
        txn_type=txn_type,
        doc_type=doc_type,
        doc_id=doc_id,
        doc_no=doc_no,
        qty_delta=qty_in,
        unit_cost_base=unit_cost,
        total_cost_base=total_cost,
        running_qty_on_hand=new_qty,
        lot_no=lot_no,
        serial_no=serial_no,
        expiry_date=expiry_date,
        posted_at=now,
        created_by=actor_id,
        updated_by=actor_id,
    )
    db.add(ledger)
    await db.flush()
    return total_cost


async def reserve_stock(
    db: AsyncSession,
    *,
    company_id: uuid.UUID,
    branch_id: Optional[uuid.UUID],
    warehouse_id: uuid.UUID,
    product_id: uuid.UUID,
    actor_id: uuid.UUID,
    qty: Decimal,
    source_type: str,
    source_id: uuid.UUID,
) -> InvStockReservation:
    """BR-005 / AC-002: Atomically reserve available stock with SELECT FOR UPDATE."""
    qty_req = round_qty(to_decimal(qty))
    bal = await _get_or_lock_balance(db, company_id, warehouse_id, product_id, actor_id)
    available = round_qty(bal.qty_on_hand - bal.qty_reserved)
    if available < qty_req:
        raise conflict(
            f"Insufficient available stock for product {product_id}: available={available}, requested={qty_req}",
            code="ERR_STOCK_CREDIT_LOCK",
        )
    bal.qty_reserved = round_qty(bal.qty_reserved + qty_req)
    bal.updated_by = actor_id

    resv = InvStockReservation(
        company_id=company_id,
        branch_id=branch_id,
        warehouse_id=warehouse_id,
        product_id=product_id,
        source_type=source_type,
        source_id=source_id,
        qty_reserved=qty_req,
        status="ACTIVE",
        created_by=actor_id,
        updated_by=actor_id,
    )
    db.add(resv)
    await db.flush()
    return resv


async def release_reservation(
    db: AsyncSession,
    *,
    company_id: uuid.UUID,
    source_type: str,
    source_id: uuid.UUID,
    actor_id: uuid.UUID,
) -> None:
    res = await db.execute(
        select(InvStockReservation).where(
            InvStockReservation.company_id == company_id,
            InvStockReservation.source_type == source_type,
            InvStockReservation.source_id == source_id,
            InvStockReservation.status == "ACTIVE",
        )
    )
    reservations = res.scalars().all()
    for resv in reservations:
        bal = await _get_or_lock_balance(db, company_id, resv.warehouse_id, resv.product_id, actor_id)
        bal.qty_reserved = max(ZERO_QTY, round_qty(bal.qty_reserved - resv.qty_reserved))
        resv.status = "RELEASED"
    await db.flush()


async def issue_stock(
    db: AsyncSession,
    *,
    company_id: uuid.UUID,
    branch_id: Optional[uuid.UUID],
    warehouse_id: uuid.UUID,
    product_id: uuid.UUID,
    actor_id: uuid.UUID,
    qty: Decimal,
    txn_type: str,
    doc_type: str,
    doc_id: uuid.UUID,
    doc_no: str,
    consume_reservation_source_id: Optional[uuid.UUID] = None,
    allow_negative_override: bool = False,
) -> Decimal:
    """BR-007, BR-008, BR-009: Row-locked stock deduction supporting FIFO and WAC costing."""
    qty_out = round_qty(to_decimal(qty))
    if qty_out <= ZERO_QTY:
        raise ValueError("Outbound quantity must be positive")

    prod_res = await db.execute(select(MdmProduct).where(MdmProduct.id == product_id, MdmProduct.company_id == company_id))
    product = prod_res.scalar_one_or_none()
    if not product:
        raise not_found("Product", product_id)
    if product.item_type == "SERVICE":
        return ZERO_MONEY

    comp_res = await db.execute(select(OrgCompany).where(OrgCompany.id == company_id))
    company = comp_res.scalar_one_or_none()
    neg_allowed = bool(allow_negative_override and company and company.allow_negative_stock)

    bal = await _get_or_lock_balance(db, company_id, warehouse_id, product_id, actor_id)

    # Consume active reservation if issuing against a Sales Order
    if consume_reservation_source_id:
        resv_res = await db.execute(
            select(InvStockReservation).where(
                InvStockReservation.company_id == company_id,
                InvStockReservation.warehouse_id == warehouse_id,
                InvStockReservation.product_id == product_id,
                InvStockReservation.source_id == consume_reservation_source_id,
                InvStockReservation.status == "ACTIVE",
            ).with_for_update()
        )
        resv = resv_res.scalar_one_or_none()
        if resv:
            release_qty = min(qty_out, resv.qty_reserved)
            bal.qty_reserved = max(ZERO_QTY, round_qty(bal.qty_reserved - release_qty))
            resv.qty_reserved = round_qty(resv.qty_reserved - release_qty)
            if resv.qty_reserved == ZERO_QTY:
                resv.status = "CONSUMED"

    available = round_qty(bal.qty_on_hand - bal.qty_reserved)
    if not neg_allowed and (available < qty_out or bal.qty_on_hand < qty_out):
        raise conflict(
            f"Negative stock prevented for SKU {product.sku}: on_hand={bal.qty_on_hand}, available={available}, requested={qty_out} (BR-007)",
            code="ERR_STOCK_CREDIT_LOCK",
        )

    total_cogs = ZERO_MONEY
    if product.costing_method in ("FIFO", "LIFO"):
        layer_order = (
            (InvCostLayer.received_at.desc(), InvCostLayer.created_at.desc())
            if product.costing_method == "LIFO"
            else (InvCostLayer.received_at.asc(), InvCostLayer.created_at.asc())
        )
        layers_res = await db.execute(
            select(InvCostLayer)
            .where(
                InvCostLayer.company_id == company_id,
                InvCostLayer.warehouse_id == warehouse_id,
                InvCostLayer.product_id == product_id,
                InvCostLayer.remaining_qty > ZERO_QTY,
            )
            .order_by(*layer_order)
            .with_for_update()
        )
        layers = layers_res.scalars().all()
        rem_to_consume = qty_out
        for layer in layers:
            if rem_to_consume <= ZERO_QTY:
                break
            take = min(rem_to_consume, layer.remaining_qty)
            layer.remaining_qty = round_qty(layer.remaining_qty - take)
            total_cogs = round_money(total_cogs + (take * layer.unit_cost_base))
            rem_to_consume = round_qty(rem_to_consume - take)
        if rem_to_consume > ZERO_QTY:
            # Fallback to standard cost only if negative override is active
            total_cogs = round_money(total_cogs + (rem_to_consume * product.standard_cost))
        effective_unit_cost = round_money(total_cogs / qty_out)
    else:
        effective_unit_cost = bal.wac_unit_cost if bal.wac_unit_cost > ZERO_MONEY else product.standard_cost
        total_cogs = round_money(qty_out * effective_unit_cost)

    bal.qty_on_hand = round_qty(bal.qty_on_hand - qty_out)
    bal.updated_by = actor_id

    now = datetime.now(timezone.utc)
    ledger = InvStockLedger(
        company_id=company_id,
        branch_id=branch_id,
        warehouse_id=warehouse_id,
        product_id=product_id,
        txn_type=txn_type,
        doc_type=doc_type,
        doc_id=doc_id,
        doc_no=doc_no,
        qty_delta=-qty_out,
        unit_cost_base=effective_unit_cost,
        total_cost_base=total_cogs,
        running_qty_on_hand=bal.qty_on_hand,
        posted_at=now,
        created_by=actor_id,
        updated_by=actor_id,
    )
    db.add(ledger)
    await db.flush()
    return total_cogs
