import uuid
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, round_money, round_qty
from app.core.deps import get_current_user
from app.core.exceptions import bad_request, not_found
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.accounting.engine import JournalLineInput, post_journal_entry
from app.modules.admin.service import next_document_number
from app.modules.inventory.engine import issue_stock, receive_stock
from app.modules.inventory.models import (
    InvStockAdjustment,
    InvStockBalance,
    InvStockLedger,
    WmsBin,
    WmsStockTransfer,
    WmsWarehouse,
)

router = APIRouter(tags=["M09 Inventory & M10 Warehouse Management"])


class WarehouseCreate(BaseModel):
    code: str
    name_en: str
    name_km: str = ""
    address: Optional[str] = None


class BinCreate(BaseModel):
    warehouse_id: uuid.UUID
    zone_type: str = "PICK_FACE"
    code: str
    max_units: Optional[Decimal] = None


class AdjustmentCreate(BaseModel):
    warehouse_id: uuid.UUID
    product_id: uuid.UUID
    qty_delta: Decimal
    unit_cost_base: Decimal
    reason_code: str = "OPENING"
    notes: str = ""


class TransferCreate(BaseModel):
    from_warehouse_id: uuid.UUID
    to_warehouse_id: uuid.UUID
    product_id: uuid.UUID
    qty: Decimal


@router.get("/wms/warehouses")
async def list_warehouses(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(WmsWarehouse).where(WmsWarehouse.company_id == ctx.company_id))
    return [{"id": str(w.id), "code": w.code, "name_en": w.name_en, "name_km": w.name_km} for w in res.scalars().all()]


@router.post("/wms/warehouses", status_code=201)
async def create_warehouse(
    payload: WarehouseCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "wms.create")
    wh = WmsWarehouse(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        code=payload.code,
        name_en=payload.name_en,
        name_km=payload.name_km,
        address=payload.address,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(wh)
    await db.commit()
    return {"id": str(wh.id), "code": wh.code}


@router.get("/wms/bins")
async def list_bins(warehouse_id: Optional[uuid.UUID] = None, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    stmt = select(WmsBin).where(WmsBin.company_id == ctx.company_id)
    if warehouse_id:
        stmt = stmt.where(WmsBin.warehouse_id == warehouse_id)
    res = await db.execute(stmt)
    return [{"id": str(b.id), "warehouse_id": str(b.warehouse_id), "zone_type": b.zone_type, "code": b.code} for b in res.scalars().all()]


@router.post("/wms/bins", status_code=201)
async def create_bin(payload: BinCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "wms.create")
    b = WmsBin(
        company_id=ctx.company_id,
        warehouse_id=payload.warehouse_id,
        zone_type=payload.zone_type,
        code=payload.code,
        max_units=payload.max_units,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(b)
    await db.commit()
    return {"id": str(b.id), "code": b.code}


@router.get("/inventory/balances")
async def list_stock_balances(
    warehouse_id: Optional[uuid.UUID] = None,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "inventory.view")
    stmt = select(InvStockBalance).where(InvStockBalance.company_id == ctx.company_id)
    if warehouse_id:
        stmt = stmt.where(InvStockBalance.warehouse_id == warehouse_id)
    res = await db.execute(stmt)
    return [
        {
            "warehouse_id": str(b.warehouse_id),
            "product_id": str(b.product_id),
            "qty_on_hand": str(b.qty_on_hand),
            "qty_reserved": str(b.qty_reserved),
            "qty_available": str(round_qty(b.qty_on_hand - b.qty_reserved)),
            "wac_unit_cost": str(b.wac_unit_cost),
        }
        for b in res.scalars().all()
    ]


@router.get("/inventory/ledger")
async def list_stock_ledger(
    product_id: Optional[uuid.UUID] = None,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "inventory.view")
    stmt = select(InvStockLedger).where(InvStockLedger.company_id == ctx.company_id).order_by(InvStockLedger.posted_at.desc())
    if product_id:
        stmt = stmt.where(InvStockLedger.product_id == product_id)
    res = await db.execute(stmt.limit(100))
    return [
        {
            "id": str(l.id),
            "doc_no": l.doc_no,
            "txn_type": l.txn_type,
            "product_id": str(l.product_id),
            "warehouse_id": str(l.warehouse_id),
            "qty_delta": str(l.qty_delta),
            "unit_cost_base": str(l.unit_cost_base),
            "total_cost_base": str(l.total_cost_base),
            "running_qty_on_hand": str(l.running_qty_on_hand),
            "posted_at": l.posted_at.isoformat(),
        }
        for l in res.scalars().all()
    ]


@router.post("/inventory/adjustments", status_code=201)
async def create_and_post_adjustment(
    payload: AdjustmentCreate,
    post_immediately: bool = True,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "inventory.post")
    doc_no = await next_document_number(db, ctx.company_id, "ADJ", prefix="ADJ")
    adj = InvStockAdjustment(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        doc_no=doc_no,
        warehouse_id=payload.warehouse_id,
        product_id=payload.product_id,
        qty_delta=round_qty(payload.qty_delta),
        unit_cost_base=round_money(payload.unit_cost_base),
        reason_code=payload.reason_code,
        notes=payload.notes,
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(adj)
    await db.flush()

    if post_immediately:
        if adj.qty_delta > 0:
            cost = await receive_stock(
                db,
                company_id=ctx.company_id,
                branch_id=adj.branch_id,
                warehouse_id=adj.warehouse_id,
                product_id=adj.product_id,
                actor_id=ctx.user_id,
                qty=adj.qty_delta,
                unit_cost_base=adj.unit_cost_base,
                txn_type="ADJ_IN",
                doc_type="STOCK_ADJUSTMENT",
                doc_id=adj.id,
                doc_no=doc_no,
            )
            je = await post_journal_entry(
                db,
                company_id=ctx.company_id,
                branch_id=adj.branch_id,
                actor_id=ctx.user_id,
                posting_date=date.today(),
                description=f"Stock Adjustment (+) {doc_no}",
                lines=[
                    JournalLineInput(account_code="1310", debit_base=cost),
                    JournalLineInput(account_code="3100" if adj.reason_code == "OPENING" else "5200", credit_base=cost),
                ],
                source_type="STOCK_ADJUSTMENT",
                source_id=adj.id,
            )
        elif adj.qty_delta < 0:
            cost = await issue_stock(
                db,
                company_id=ctx.company_id,
                branch_id=adj.branch_id,
                warehouse_id=adj.warehouse_id,
                product_id=adj.product_id,
                actor_id=ctx.user_id,
                qty=abs(adj.qty_delta),
                txn_type="ADJ_OUT",
                doc_type="STOCK_ADJUSTMENT",
                doc_id=adj.id,
                doc_no=doc_no,
            )
            je = await post_journal_entry(
                db,
                company_id=ctx.company_id,
                branch_id=adj.branch_id,
                actor_id=ctx.user_id,
                posting_date=date.today(),
                description=f"Stock Adjustment (-) {doc_no}",
                lines=[
                    JournalLineInput(account_code="5200", debit_base=cost),
                    JournalLineInput(account_code="1310", credit_base=cost),
                ],
                source_type="STOCK_ADJUSTMENT",
                source_id=adj.id,
            )
        else:
            raise bad_request("Adjustment qty_delta cannot be 0")
        adj.journal_entry_id = je.id
        adj.status = "POSTED"

    await db.commit()
    return {"id": str(adj.id), "doc_no": adj.doc_no, "status": adj.status}


@router.post("/wms/transfers", status_code=201)
async def create_and_dispatch_transfer(
    payload: TransferCreate,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """BR-010: Step 1 of 2-step transfer — deduct source warehouse into IN_TRANSIT preserving cost."""
    enforce_permission(ctx, "wms.create")
    doc_no = await next_document_number(db, ctx.company_id, "TRF", prefix="TRF")
    trf = WmsStockTransfer(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        doc_no=doc_no,
        from_warehouse_id=payload.from_warehouse_id,
        to_warehouse_id=payload.to_warehouse_id,
        product_id=payload.product_id,
        qty=round_qty(payload.qty),
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(trf)
    await db.flush()

    total_cost = await issue_stock(
        db,
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        warehouse_id=trf.from_warehouse_id,
        product_id=trf.product_id,
        actor_id=ctx.user_id,
        qty=trf.qty,
        txn_type="TRF_OUT",
        doc_type="STOCK_TRANSFER",
        doc_id=trf.id,
        doc_no=doc_no,
    )
    trf.transferred_unit_cost = round_money(total_cost / trf.qty)
    trf.status = "IN_TRANSIT"
    await db.commit()
    return {"id": str(trf.id), "doc_no": doc_no, "status": trf.status, "unit_cost": str(trf.transferred_unit_cost)}


@router.post("/wms/transfers/{transfer_id}/receive")
async def receive_transfer(
    transfer_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """BR-010: Step 2 of 2-step transfer — credit destination warehouse preserving source cost."""
    enforce_permission(ctx, "wms.post")
    trf = (
        await db.execute(select(WmsStockTransfer).where(WmsStockTransfer.id == transfer_id, WmsStockTransfer.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not trf:
        raise not_found("Stock Transfer", transfer_id)
    if trf.status != "IN_TRANSIT":
        raise bad_request("Transfer must be IN_TRANSIT before receiving")

    await receive_stock(
        db,
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        warehouse_id=trf.to_warehouse_id,
        product_id=trf.product_id,
        actor_id=ctx.user_id,
        qty=trf.qty,
        unit_cost_base=trf.transferred_unit_cost,
        txn_type="TRF_IN",
        doc_type="STOCK_TRANSFER",
        doc_id=trf.id,
        doc_no=trf.doc_no,
    )
    trf.status = "RECEIVED"
    await db.commit()
    return {"id": str(trf.id), "doc_no": trf.doc_no, "status": trf.status}


@router.get("/inventory/traceability")
async def trace_serial_or_lot(
    serial_no: Optional[str] = None,
    lot_no: Optional[str] = None,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """FR-091: End-to-end serial number / batch lot traceability lookup."""
    enforce_permission(ctx, "inventory.view")
    stmt = select(InvStockLedger).where(InvStockLedger.company_id == ctx.company_id)
    if serial_no:
        stmt = stmt.where(InvStockLedger.serial_no == serial_no)
    if lot_no:
        stmt = stmt.where(InvStockLedger.lot_no == lot_no)
    res = await db.execute(stmt.order_by(InvStockLedger.posted_at.asc()))
    return [
        {
            "doc_no": l.doc_no,
            "txn_type": l.txn_type,
            "warehouse_id": str(l.warehouse_id),
            "product_id": str(l.product_id),
            "qty_delta": str(l.qty_delta),
            "lot_no": l.lot_no,
            "serial_no": l.serial_no,
            "expiry_date": l.expiry_date.isoformat() if l.expiry_date else None,
            "posted_at": l.posted_at.isoformat(),
        }
        for l in res.scalars().all()
    ]
