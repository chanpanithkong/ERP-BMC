"""Multi-table domain calculators for PR->PO conversion, MRP explosion, bank auto-match, and billing schedules."""

import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, round_money, round_qty
from app.core.exceptions import bad_request, not_found
from app.core.rbac import CurrentUserContext
from app.modules.accounting.engine import JournalLineInput, post_journal_entry
from app.modules.accounting.models import AccBankReconciliation, AccBankStatementLine, AccJournalLine
from app.modules.admin.service import next_document_number, write_audit_log
from app.modules.inventory.models import InvStockBalance, WmsWarehouse
from app.modules.manufacturing.models import MfgBom, MfgBomLine
from app.modules.purchasing.models import PurOrder, PurOrderLine, PurRequisition, PurSupplier
from app.modules.sales.models import SalesOrder, SalesOrderLine
from app.modules.srs_models import (
    CshReconciliationMatch,
    MfgProductionPlan,
    PrjBillingSchedule,
    PrjServiceContract,
    PurRequestLine,
)


async def convert_purchase_request_to_po(
    db: AsyncSession,
    ctx: CurrentUserContext,
    pr_id: uuid.UUID,
    payload: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """WF: Convert approved/submitted Purchase Request + lines into a real DRAFT Purchase Order."""
    payload = payload or {}
    pr = (await db.execute(select(PurRequisition).where(PurRequisition.id == pr_id, PurRequisition.company_id == ctx.company_id))).scalar_one_or_none()
    if not pr:
        raise not_found("PurchaseRequest", pr_id)

    sup_id_raw = payload.get("supplier_id")
    if sup_id_raw:
        supplier = (await db.execute(select(PurSupplier).where(PurSupplier.id == uuid.UUID(str(sup_id_raw)), PurSupplier.company_id == ctx.company_id))).scalar_one_or_none()
    else:
        supplier = (await db.execute(select(PurSupplier).where(PurSupplier.company_id == ctx.company_id).limit(1))).scalar_one_or_none()
    if not supplier:
        raise bad_request("No supplier available to generate Purchase Order")

    wh_id_raw = payload.get("warehouse_id")
    if wh_id_raw:
        wh = (await db.execute(select(WmsWarehouse).where(WmsWarehouse.id == uuid.UUID(str(wh_id_raw)), WmsWarehouse.company_id == ctx.company_id))).scalar_one_or_none()
    else:
        wh = (await db.execute(select(WmsWarehouse).where(WmsWarehouse.company_id == ctx.company_id).limit(1))).scalar_one_or_none()
    if not wh:
        raise bad_request("No warehouse available to generate Purchase Order")

    pr_lines = (await db.execute(select(PurRequestLine).where(PurRequestLine.parent_id == pr.id))).scalars().all()
    po_no = await next_document_number(db, ctx.company_id, "PO", prefix="PO")
    po = PurOrder(
        company_id=ctx.company_id,
        branch_id=pr.branch_id,
        requisition_id=pr.id,
        doc_no=po_no,
        supplier_id=supplier.id,
        warehouse_id=wh.id,
        order_date=date.today(),
        currency="USD",
        fx_rate_to_base=Decimal("1.000000"),
        status="DRAFT",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(po)
    await db.flush()

    total = ZERO_MONEY
    for ln in pr_lines:
        rem = round_qty(ln.quantity - ln.qty_ordered)
        if rem <= 0 or not ln.product_id:
            continue
        line_amt = round_money(rem * ln.estimated_unit_cost)
        total = round_money(total + line_amt)
        db.add(
            PurOrderLine(
                company_id=ctx.company_id,
                purchase_order_id=po.id,
                product_id=ln.product_id,
                qty_ordered=rem,
                unit_cost_txn=ln.estimated_unit_cost,
                line_total_txn=line_amt,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
        )
        ln.qty_ordered = ln.quantity

    po.subtotal_txn = total
    po.total_txn = total
    po.total_base = total
    pr.status = "CONVERTED"
    await write_audit_log(db, company_id=ctx.company_id, actor_id=ctx.user_id, entity_type="pur_requisitions", entity_id=pr.id, action="CONVERTED_TO_PO", before_after={"po_no": po_no})
    await db.commit()
    return {"id": str(po.id), "doc_no": po.doc_no, "source_pr_id": str(pr.id), "total_base": str(po.total_base), "lines_converted": len(pr_lines)}


async def explode_production_plan(
    db: AsyncSession,
    ctx: CurrentUserContext,
    plan_id: uuid.UUID,
) -> dict[str, Any]:
    """M11 MRP Explosion: Compute net material requirements across open Sales Orders vs Stock Balances and BOMs."""
    plan = (await db.execute(select(MfgProductionPlan).where(MfgProductionPlan.id == plan_id, MfgProductionPlan.company_id == ctx.company_id))).scalar_one_or_none()
    if not plan:
        raise not_found("ProductionPlan", plan_id)

    boms = (await db.execute(select(MfgBom).where(MfgBom.company_id == ctx.company_id, MfgBom.is_active.is_(True)))).scalars().all()
    bom_by_prod = {b.product_id: b for b in boms}

    so_lines = (
        await db.execute(
            select(SalesOrderLine)
            .join(SalesOrder, SalesOrder.id == SalesOrderLine.sales_order_id)
            .where(SalesOrder.company_id == ctx.company_id, SalesOrder.status.in_(["CONFIRMED", "DRAFT"]))
        )
    ).scalars().all()

    bal_rows = (await db.execute(select(InvStockBalance).where(InvStockBalance.company_id == ctx.company_id))).scalars().all()
    avail_by_prod: dict[uuid.UUID, Decimal] = {}
    for b in bal_rows:
        avail_by_prod[b.product_id] = avail_by_prod.get(b.product_id, Decimal("0")) + (b.qty_on_hand - b.qty_reserved)

    requirements = []
    for sol in so_lines:
        need_qty = sol.qty - sol.qty_delivered
        if need_qty <= 0 or sol.product_id not in bom_by_prod:
            continue
        bom = bom_by_prod[sol.product_id]
        bom_lines = (await db.execute(select(MfgBomLine).where(MfgBomLine.bom_id == bom.id))).scalars().all()
        for bl in bom_lines:
            gross = round_qty(need_qty * bl.qty_required / (bom.output_qty or Decimal("1")))
            on_hand = avail_by_prod.get(bl.component_product_id, Decimal("0"))
            shortage = max(Decimal("0"), round_qty(gross - on_hand))
            requirements.append(
                {
                    "finished_product_id": str(sol.product_id),
                    "component_product_id": str(bl.component_product_id),
                    "gross_required_qty": str(gross),
                    "available_qty": str(on_hand),
                    "net_shortage_qty": str(shortage),
                }
            )

    plan.mrp_result = {"computed_at": date.today().isoformat(), "component_requirements": requirements}
    plan.status = "EXPLODED"
    await write_audit_log(db, company_id=ctx.company_id, actor_id=ctx.user_id, entity_type="production_plans", entity_id=plan.id, action="MRP_EXPLODED", before_after={"items": len(requirements)})
    await db.commit()
    return {"id": str(plan.id), "doc_no": plan.doc_no, "status": plan.status, "mrp_result": plan.mrp_result}


async def auto_match_bank_reconciliation(
    db: AsyncSession,
    ctx: CurrentUserContext,
    recon_id: uuid.UUID,
) -> dict[str, Any]:
    """M16 Cash: Auto-match unmatched bank statement lines to GL journal lines of matching amount."""
    recon = (await db.execute(select(AccBankReconciliation).where(AccBankReconciliation.id == recon_id, AccBankReconciliation.company_id == ctx.company_id))).scalar_one_or_none()
    if not recon:
        raise not_found("BankReconciliation", recon_id)

    stmt_lines = (
        await db.execute(
            select(AccBankStatementLine).where(
                AccBankStatementLine.bank_reconciliation_id == recon.id,
                AccBankStatementLine.is_matched.is_(False),
            )
        )
    ).scalars().all()

    gl_lines = (await db.execute(select(AccJournalLine).where(AccJournalLine.company_id == ctx.company_id).limit(500))).scalars().all()
    matched_count = 0
    for sl in stmt_lines:
        target_amt = abs(sl.amount)
        cand = next((g for g in gl_lines if abs(g.debit_base - g.credit_base) == target_amt), None)
        if cand:
            sl.is_matched = True
            sl.matched_journal_line_id = cand.id
            db.add(
                CshReconciliationMatch(
                    company_id=ctx.company_id,
                    bank_reconciliation_id=recon.id,
                    statement_line_id=sl.id,
                    journal_line_id=cand.id,
                    match_type="auto",
                    matched_amount=round_money(target_amt),
                    created_by=ctx.user_id,
                    updated_by=ctx.user_id,
                )
            )
            matched_count += 1
    await db.commit()
    return {"id": str(recon.id), "matched_lines": matched_count, "scanned_lines": len(stmt_lines)}


async def generate_contract_billing_schedule(
    db: AsyncSession,
    ctx: CurrentUserContext,
    contract_id: uuid.UUID,
) -> dict[str, Any]:
    """M12 Projects: Generate recurring billing schedules for a service contract."""
    contract = (await db.execute(select(PrjServiceContract).where(PrjServiceContract.id == contract_id, PrjServiceContract.company_id == ctx.company_id))).scalar_one_or_none()
    if not contract:
        raise not_found("ServiceContract", contract_id)

    step_days = {"monthly": 30, "quarterly": 90, "annual": 365}.get(contract.billing_frequency.lower(), 30)
    cur = contract.start_date
    created = 0
    while cur <= contract.end_date and created < 36:
        db.add(
            PrjBillingSchedule(
                company_id=ctx.company_id,
                source_type="service_contract",
                source_id=contract.id,
                billing_date=cur,
                amount=contract.recurring_amount,
                status="planned",
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
        )
        cur = cur + timedelta(days=step_days)
        created += 1
    contract.status = "ACTIVE"
    await db.commit()
    return {"contract_id": str(contract.id), "schedules_created": created}


async def post_opening_balances_journal(
    db: AsyncSession,
    ctx: CurrentUserContext,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """M13 Accounting: Post balanced opening trial balance journal entry."""
    lines_raw = payload.get("lines") or []
    if not lines_raw:
        raise bad_request("Opening balance lines required")
    je_lines = [
        JournalLineInput(
            account_code=str(ln["account_code"]),
            debit_base=round_money(Decimal(str(ln.get("debit_base", "0")))),
            credit_base=round_money(Decimal(str(ln.get("credit_base", "0")))),
            description=str(ln.get("description") or "Opening Balance"),
        )
        for ln in lines_raw
    ]
    pdate = date.fromisoformat(str(payload.get("posting_date") or date.today().isoformat()))
    je = await post_journal_entry(
        db,
        company_id=ctx.company_id,
        branch_id=ctx.active_branch_id,
        actor_id=ctx.user_id,
        posting_date=pdate,
        description=str(payload.get("description") or "Opening Balances Cutover"),
        lines=je_lines,
        source_type="OPENING_BALANCE",
    )
    await db.commit()
    return {"id": str(je.id), "je_no": je.je_no, "total_debit_base": str(je.total_debit_base)}
