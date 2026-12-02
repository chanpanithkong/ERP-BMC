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
from app.modules.manufacturing.models import MfgBom, MfgBomLine, MfgWorkOrder

router = APIRouter(prefix="/mfg", tags=["M11 Manufacturing & MRP (Optional)"])


class BomLineInput(BaseModel):
    component_product_id: uuid.UUID
    qty_required: Decimal
    scrap_pct: Decimal = Decimal("0.000")


class BomCreate(BaseModel):
    bom_code: str
    product_id: uuid.UUID
    output_qty: Decimal = Decimal("1.000000")
    lines: list[BomLineInput]


class WorkOrderCreate(BaseModel):
    bom_id: uuid.UUID
    warehouse_id: uuid.UUID
    planned_qty: Decimal
    direct_labor_base: Decimal = Decimal("0.0000")
    overhead_base: Decimal = Decimal("0.0000")
    due_date: date


@router.get("/boms")
async def list_boms(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "mfg.view")
    res = await db.execute(select(MfgBom).where(MfgBom.company_id == ctx.company_id))
    return [{"id": str(b.id), "bom_code": b.bom_code, "product_id": str(b.product_id), "output_qty": str(b.output_qty)} for b in res.scalars().all()]


@router.post("/boms", status_code=201)
async def create_bom(payload: BomCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "mfg.create")
    bom = MfgBom(
        company_id=ctx.company_id,
        bom_code=payload.bom_code,
        product_id=payload.product_id,
        output_qty=round_qty(payload.output_qty),
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
        lines=[
            MfgBomLine(
                company_id=ctx.company_id,
                component_product_id=ln.component_product_id,
                qty_required=round_qty(ln.qty_required),
                scrap_pct=ln.scrap_pct,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
            for ln in payload.lines
        ],
    )
    db.add(bom)
    await db.commit()
    return {"id": str(bom.id), "bom_code": bom.bom_code}


@router.get("/work-orders")
async def list_work_orders(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "mfg.view")
    res = await db.execute(select(MfgWorkOrder).where(MfgWorkOrder.company_id == ctx.company_id))
    return [
        {
            "id": str(w.id),
            "doc_no": w.doc_no,
            "planned_qty": str(w.planned_qty),
            "completed_qty": str(w.completed_qty),
            "status": w.status,
        }
        for w in res.scalars().all()
    ]


@router.post("/work-orders", status_code=201)
async def create_work_order(payload: WorkOrderCreate, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "mfg.create")
    doc_no = await next_document_number(db, ctx.company_id, "WO", prefix="WO-MFG")
    wo = MfgWorkOrder(
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        doc_no=doc_no,
        bom_id=payload.bom_id,
        warehouse_id=payload.warehouse_id,
        planned_qty=round_qty(payload.planned_qty),
        direct_labor_base=round_money(payload.direct_labor_base),
        overhead_base=round_money(payload.overhead_base),
        due_date=payload.due_date,
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(wo)
    await db.commit()
    return {"id": str(wo.id), "doc_no": wo.doc_no}


@router.post("/work-orders/{wo_id}/complete")
async def complete_work_order(wo_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """FR-103 & FR-104: Issue raw materials and roll up WIP cost into Finished Goods inventory."""
    enforce_permission(ctx, "mfg.post")
    wo = (await db.execute(select(MfgWorkOrder).where(MfgWorkOrder.id == wo_id, MfgWorkOrder.company_id == ctx.company_id))).scalar_one_or_none()
    if not wo:
        raise not_found("Work Order", wo_id)
    if wo.status == "COMPLETED":
        raise bad_request("Work Order already completed")

    bom = (await db.execute(select(MfgBom).where(MfgBom.id == wo.bom_id))).scalar_one()
    bom_lines = (await db.execute(select(MfgBomLine).where(MfgBomLine.bom_id == bom.id))).scalars().all()

    raw_cost = ZERO_MONEY
    scale = wo.planned_qty / bom.output_qty
    for ln in bom_lines:
        comp_qty = round_qty(ln.qty_required * scale * (Decimal("1") + ln.scrap_pct / Decimal("100")))
        c = await issue_stock(
            db,
            company_id=ctx.company_id,
            branch_id=wo.branch_id,
            warehouse_id=wo.warehouse_id,
            product_id=ln.component_product_id,
            actor_id=ctx.user_id,
            qty=comp_qty,
            txn_type="MFG_OUT",
            doc_type="WORK_ORDER",
            doc_id=wo.id,
            doc_no=wo.doc_no,
        )
        raw_cost = round_money(raw_cost + c)

    total_fg_cost = round_money(raw_cost + wo.direct_labor_base + wo.overhead_base)
    fg_unit_cost = round_money(total_fg_cost / wo.planned_qty)
    await receive_stock(
        db,
        company_id=ctx.company_id,
        branch_id=wo.branch_id,
        warehouse_id=wo.warehouse_id,
        product_id=bom.product_id,
        actor_id=ctx.user_id,
        qty=wo.planned_qty,
        unit_cost_base=fg_unit_cost,
        txn_type="MFG_IN",
        doc_type="WORK_ORDER",
        doc_id=wo.id,
        doc_no=wo.doc_no,
    )

    je_lines = [
        JournalLineInput(account_code="1310", debit_base=total_fg_cost, description=f"FG Receipt {wo.doc_no}"),
        JournalLineInput(account_code="1310", credit_base=raw_cost, description=f"Raw Material Issue {wo.doc_no}"),
    ]
    alloc = round_money(wo.direct_labor_base + wo.overhead_base)
    if alloc > ZERO_MONEY:
        je_lines.append(JournalLineInput(account_code="5300", credit_base=alloc, description=f"Mfg Labor/OH Absorption {wo.doc_no}"))

    je = await post_journal_entry(
        db,
        company_id=ctx.company_id,
        branch_id=wo.branch_id,
        actor_id=ctx.user_id,
        posting_date=date.today(),
        description=f"Work Order Completion {wo.doc_no}",
        lines=je_lines,
        source_type="WORK_ORDER",
        source_id=wo.id,
    )
    wo.completed_qty = wo.planned_qty
    wo.total_wip_cost_base = total_fg_cost
    wo.journal_entry_id = je.id
    wo.status = "COMPLETED"
    await db.commit()
    return {"id": str(wo.id), "doc_no": wo.doc_no, "total_fg_cost_base": str(total_fg_cost), "fg_unit_cost": str(fg_unit_cost)}


@router.get("/mrp")
async def compute_mrp_netting(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """FR-102: Material Requirements Planning (MRP) netting across open WOs vs stock on hand."""
    from app.modules.inventory.models import InvStockBalance

    enforce_permission(ctx, "mfg.view")
    open_wos = (
        await db.execute(select(MfgWorkOrder).where(MfgWorkOrder.company_id == ctx.company_id, MfgWorkOrder.status.in_(["DRAFT", "IN_PROGRESS"])))
    ).scalars().all()
    requirements: dict[str, Decimal] = {}
    for wo in open_wos:
        bom = (await db.execute(select(MfgBom).where(MfgBom.id == wo.bom_id))).scalar_one()
        bom_lines = (await db.execute(select(MfgBomLine).where(MfgBomLine.bom_id == bom.id))).scalars().all()
        scale = (wo.planned_qty - wo.completed_qty) / bom.output_qty
        for ln in bom_lines:
            pid = str(ln.component_product_id)
            need = round_qty(ln.qty_required * scale)
            requirements[pid] = round_qty(requirements.get(pid, Decimal("0.000000")) + need)

    result = []
    for pid, required_qty in requirements.items():
        bal_rows = (
            await db.execute(
                select(InvStockBalance).where(
                    InvStockBalance.company_id == ctx.company_id,
                    InvStockBalance.product_id == uuid.UUID(pid),
                )
            )
        ).scalars().all()
        avail = sum((round_qty(b.qty_on_hand - b.qty_reserved) for b in bal_rows), Decimal("0.000000"))
        shortage = max(Decimal("0.000000"), round_qty(required_qty - avail))
        result.append({"component_product_id": pid, "required_qty": str(required_qty), "available_qty": str(avail), "net_shortage": str(shortage)})
    return result
