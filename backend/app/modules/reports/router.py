import csv
import io
from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, round_money
from app.core.deps import get_current_user
from app.core.exceptions import not_found
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.accounting.models import AccAccount, AccBankAccount, AccJournalEntry, AccJournalLine
from app.modules.accounting.router import balance_sheet, cash_flow_statement, profit_and_loss, trial_balance
from app.modules.admin.models import SysAuditLog
from app.modules.crm.models import CrmCustomer
from app.modules.expenses.models import ExpBudget
from app.modules.fixed_assets.models import FamAsset, FamDepreciationSchedule
from app.modules.hr.models import HrEmployee
from app.modules.inventory.models import InvCostLayer, InvStockBalance, InvStockLedger
from app.modules.manufacturing.models import MfgWorkOrder
from app.modules.mdm.models import MdmProduct
from app.modules.org.models import OrgBranch
from app.modules.payroll.models import PayRun
from app.modules.projects.models import PrjProject
from app.modules.purchasing.models import PurOrder, PurSupplier, PurSupplierBill
from app.modules.sales.models import SalesInvoice, SalesInvoiceLine

router = APIRouter(prefix="/reports", tags=["M22 Reports & Analytics (32 Reports)"])

STANDARD_REPORTS = [
    {"id": "RPT-001", "category": "Executive", "name_en": "Executive KPI Report", "name_km": "របាយការណ៍សូចនាករប្រតិបត្តិ"},
    {"id": "RPT-002", "category": "Sales", "name_en": "Sales Summary", "name_km": "សង្ខេបការលក់"},
    {"id": "RPT-003", "category": "Sales", "name_en": "Sales by Product", "name_km": "ការលក់តាមផលិតផល"},
    {"id": "RPT-004", "category": "Sales", "name_en": "Sales by Customer", "name_km": "ការលក់តាមអតិថិជន"},
    {"id": "RPT-005", "category": "Sales", "name_en": "Sales by Branch", "name_km": "ការលក់តាមសាខា"},
    {"id": "RPT-006", "category": "Sales", "name_en": "Sales Profitability", "name_km": "ប្រាក់ចំណេញពីការលក់"},
    {"id": "RPT-007", "category": "Purchasing", "name_en": "Purchase Summary", "name_km": "សង្ខេបការបញ្ជាទិញ"},
    {"id": "RPT-008", "category": "Purchasing", "name_en": "Supplier Performance", "name_km": "ប្រសិទ្ធភាពអ្នកផ្គត់ផ្គង់"},
    {"id": "RPT-009", "category": "Inventory", "name_en": "Stock Balance", "name_km": "សមតុល្យស្តុក"},
    {"id": "RPT-010", "category": "Inventory", "name_en": "Stock Movement Ledger", "name_km": "បញ្ជីចលនាស្តុក"},
    {"id": "RPT-011", "category": "Inventory", "name_en": "Stock Valuation (FIFO/WAC)", "name_km": "ការវាយតម្លៃស្តុក"},
    {"id": "RPT-012", "category": "Inventory", "name_en": "Inventory Aging", "name_km": "អាយុកាលស្តុក"},
    {"id": "RPT-013", "category": "Inventory", "name_en": "Low Stock Alert", "name_km": "ការជូនដំណឹងស្តុកទាប"},
    {"id": "RPT-014", "category": "Inventory", "name_en": "Expiring Products", "name_km": "ផលិតផលជិតផុតកំណត់"},
    {"id": "RPT-015", "category": "Accounting", "name_en": "General Ledger", "name_km": "សៀវភៅធំទូទៅ"},
    {"id": "RPT-016", "category": "Accounting", "name_en": "Trial Balance", "name_km": "តារាងតុល្យភាពសាកល្បង"},
    {"id": "RPT-017", "category": "Accounting", "name_en": "Balance Sheet", "name_km": "តារាងតុល្យការ"},
    {"id": "RPT-018", "category": "Accounting", "name_en": "Profit & Loss", "name_km": "របាយការណ៍ចំណេញ និងខាត"},
    {"id": "RPT-019", "category": "Accounting", "name_en": "Cash Flow Statement", "name_km": "របាយការណ៍លំហូរសាច់ប្រាក់"},
    {"id": "RPT-020", "category": "Accounting", "name_en": "AR Aging", "name_km": "អាយុកាលគណនីត្រូវទទួល"},
    {"id": "RPT-021", "category": "Accounting", "name_en": "AP Aging", "name_km": "អាយុកាលគណនីត្រូវបង់"},
    {"id": "RPT-022", "category": "Accounting", "name_en": "Bank Reconciliation & VAT Tax Report", "name_km": "ផ្ទៀងផ្ទាត់ធនាគារ និងពន្ធ VAT"},
    {"id": "RPT-023", "category": "HR & Payroll", "name_en": "Payroll Summary (ToS & NSSF)", "name_km": "សង្ខេបប្រាក់បៀវត្សរ៍ (ToS & NSSF)"},
    {"id": "RPT-024", "category": "HR & Payroll", "name_en": "Employee & Attendance Directory", "name_km": "បញ្ជីបុគ្គលិក និងវត្តមាន"},
    {"id": "RPT-025", "category": "Fixed Assets", "name_en": "Fixed Asset Register", "name_km": "បញ្ជីទ្រព្យសកម្ម"},
    {"id": "RPT-026", "category": "Fixed Assets", "name_en": "Depreciation Report", "name_km": "របាយការណ៍រំលស់"},
    {"id": "RPT-027", "category": "Expenses", "name_en": "Budget vs. Actual", "name_km": "ថវិកាធៀបនឹងចំណាយជាក់ស្តែង"},
    {"id": "RPT-028", "category": "Projects", "name_en": "Project Profitability", "name_km": "ប្រាក់ចំណេញគម្រោង"},
    {"id": "RPT-029", "category": "Manufacturing", "name_en": "Production Cost", "name_km": "ថ្លៃដើមផលិតកម្ម"},
    {"id": "RPT-030", "category": "Tax", "name_en": "GDT Monthly Tax Return Summary", "name_km": "សង្ខេបប្រកាសពន្ធប្រចាំខែ"},
    {"id": "RPT-031", "category": "Accounting", "name_en": "Multi-Branch Consolidated Statement", "name_km": "របាយការណ៍ហិរញ្ញវត្សរួមតាមសាខា"},
    {"id": "RPT-032", "category": "Security", "name_en": "Audit Trail & Security Exception Log", "name_km": "កំណត់ត្រាសវនកម្ម និងសុវត្ថិភាព"},
]


@router.get("")
async def list_reports(ctx: CurrentUserContext = Depends(get_current_user)):
    enforce_permission(ctx, "reports.view")
    return STANDARD_REPORTS


@router.get("/catalog")
async def reports_catalog(ctx: CurrentUserContext = Depends(get_current_user)):
    enforce_permission(ctx, "rpt.catalog:V")
    return STANDARD_REPORTS


@router.get("/runs")
async def list_report_runs(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "reports.view")
    from app.modules.docs_notify.models import RptRun
    rows = (await db.execute(select(RptRun).where(RptRun.company_id == ctx.company_id).order_by(RptRun.created_at.desc()).limit(100))).scalars().all()
    return [
        {"id": str(r.id), "report_code": r.report_code, "output_format": r.output_format, "row_count": r.row_count, "created_at": r.created_at.isoformat()}
        for r in rows
    ]


@router.post("/runs", status_code=201)
async def create_report_run(
    report_code: str = Query(default="RPT-001"),
    output_format: str = Query(default="JSON"),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "reports.export")
    from app.modules.docs_notify.models import RptRun
    headers, rows = await _fetch_report_rows(report_code, ctx, db)
    run = RptRun(
        company_id=ctx.company_id,
        report_code=report_code,
        output_format=output_format.upper(),
        row_count=len(rows),
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(run)
    await db.commit()
    return {"id": str(run.id), "report_code": run.report_code, "output_format": run.output_format, "row_count": run.row_count, "headers": headers}


@router.get("/runs/{run_id}")
async def get_report_run(run_id: str, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "reports.view")
    import uuid as _uuid
    from app.modules.docs_notify.models import RptRun
    run = (await db.execute(select(RptRun).where(RptRun.id == _uuid.UUID(run_id), RptRun.company_id == ctx.company_id))).scalar_one_or_none()
    if not run:
        raise not_found("ReportRun", run_id)
    return {"id": str(run.id), "report_code": run.report_code, "output_format": run.output_format, "row_count": run.row_count}


@router.get("/runs/{run_id}/download")
async def download_report_run(run_id: str, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "reports.export")
    import uuid as _uuid
    from app.modules.docs_notify.models import RptRun
    run = (await db.execute(select(RptRun).where(RptRun.id == _uuid.UUID(run_id), RptRun.company_id == ctx.company_id))).scalar_one_or_none()
    if not run:
        raise not_found("ReportRun", run_id)
    fmt = run.output_format.lower()
    if fmt not in ("json", "csv", "xlsx", "pdf"):
        fmt = "csv"
    return await export_report(report_id=run.report_code, fmt=fmt, ctx=ctx, db=db)


@router.get("/saved")
async def list_saved_reports(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "reports.view")
    from app.modules.docs_notify.models import RptDefinition
    rows = (await db.execute(select(RptDefinition).where(RptDefinition.company_id == ctx.company_id))).scalars().all()
    return [{"id": str(r.id), "report_code": r.report_code, "category": r.category, "name_en": r.name_en, "name_km": r.name_km} for r in rows]


async def _fetch_report_rows(report_id: str, ctx: CurrentUserContext, db: AsyncSession) -> tuple[list[str], list[list[Any]]]:
    if report_id == "RPT-001":
        pl = await profit_and_loss(ctx=ctx, db=db)
        bs = await balance_sheet(ctx=ctx, db=db)
        return ["KPI", "Amount (USD Base)"], [
            ["Total Revenue", pl.get("revenue", "0")],
            ["Total COGS", pl.get("cogs", "0")],
            ["Gross Profit", pl.get("gross_profit", "0")],
            ["Operating Expenses", pl.get("expenses", "0")],
            ["Net Profit", pl.get("net_profit", "0")],
            ["Total Assets", bs.get("assets", "0")],
            ["Total Liabilities", bs.get("liabilities", "0")],
        ]

    if report_id == "RPT-002":
        rows = (
            await db.execute(
                select(
                    SalesInvoice.status,
                    SalesInvoice.currency,
                    func.count(SalesInvoice.id),
                    func.coalesce(func.sum(SalesInvoice.subtotal_txn * SalesInvoice.fx_rate_to_base), 0),
                    func.coalesce(func.sum(SalesInvoice.tax_amount_txn * SalesInvoice.fx_rate_to_base), 0),
                    func.coalesce(func.sum(SalesInvoice.total_amount_base), 0),
                )
                .where(SalesInvoice.company_id == ctx.company_id)
                .group_by(SalesInvoice.status, SalesInvoice.currency)
            )
        ).all()
        return ["Status", "Currency", "Invoices", "Subtotal ($)", "Tax ($)", "Grand Total ($)"], [
            [r[0], r[1], str(r[2]), str(round_money(Decimal(str(r[3])))), str(round_money(Decimal(str(r[4])))), str(round_money(Decimal(str(r[5]))))] for r in rows
        ]

    if report_id == "RPT-003":
        rows = (
            await db.execute(
                select(MdmProduct.sku, MdmProduct.name_en, func.sum(SalesInvoiceLine.qty), func.sum(SalesInvoiceLine.line_total_txn))
                .join(SalesInvoiceLine, SalesInvoiceLine.product_id == MdmProduct.id)
                .where(MdmProduct.company_id == ctx.company_id)
                .group_by(MdmProduct.sku, MdmProduct.name_en)
            )
        ).all()
        return ["SKU", "Product", "Qty Sold", "Revenue"], [[r[0], r[1], str(r[2] or 0), str(r[3] or 0)] for r in rows]

    if report_id == "RPT-004":
        rows = (
            await db.execute(
                select(CrmCustomer.customer_code, CrmCustomer.name_en, func.count(SalesInvoice.id), func.sum(SalesInvoice.total_amount_base))
                .join(SalesInvoice, SalesInvoice.customer_id == CrmCustomer.id)
                .where(CrmCustomer.company_id == ctx.company_id)
                .group_by(CrmCustomer.customer_code, CrmCustomer.name_en)
            )
        ).all()
        return ["Code", "Customer", "Invoices", "Total Base ($)"], [[r[0], r[1], str(r[2]), str(r[3] or 0)] for r in rows]

    if report_id == "RPT-005":
        rows = (
            await db.execute(
                select(OrgBranch.code, OrgBranch.name_en, func.count(SalesInvoice.id), func.coalesce(func.sum(SalesInvoice.total_amount_base), 0))
                .join(SalesInvoice, SalesInvoice.branch_id == OrgBranch.id, isouter=True)
                .where(OrgBranch.company_id == ctx.company_id)
                .group_by(OrgBranch.code, OrgBranch.name_en)
            )
        ).all()
        return ["Branch Code", "Branch Name", "Invoices", "Sales Base ($)"], [
            [r[0], r[1], str(r[2]), str(round_money(Decimal(str(r[3]))))] for r in rows
        ]

    if report_id == "RPT-006":
        rows = (
            await db.execute(
                select(
                    MdmProduct.sku,
                    MdmProduct.name_en,
                    func.coalesce(func.sum(SalesInvoiceLine.qty), 0),
                    func.coalesce(func.sum(SalesInvoiceLine.line_total_txn), 0),
                    func.coalesce(func.sum(SalesInvoiceLine.qty * MdmProduct.standard_cost), 0),
                )
                .join(SalesInvoiceLine, SalesInvoiceLine.product_id == MdmProduct.id)
                .where(MdmProduct.company_id == ctx.company_id)
                .group_by(MdmProduct.sku, MdmProduct.name_en)
            )
        ).all()
        return ["SKU", "Product", "Qty", "Revenue ($)", "Est. Cost ($)", "Gross Margin ($)"], [
            [r[0], r[1], str(r[2]), str(round_money(Decimal(str(r[3])))), str(round_money(Decimal(str(r[4])))), str(round_money(Decimal(str(r[3])) - Decimal(str(r[4]))))] for r in rows
        ]

    if report_id in ("RPT-007", "RPT-008"):
        rows = (
            await db.execute(
                select(PurOrder.doc_no, PurSupplier.name_en, PurOrder.order_date, PurOrder.currency, PurOrder.total_base, PurOrder.status)
                .join(PurSupplier, PurSupplier.id == PurOrder.supplier_id)
                .where(PurOrder.company_id == ctx.company_id)
                .order_by(PurOrder.order_date.desc())
            )
        ).all()
        return ["PO No", "Supplier", "Order Date", "CCY", "Total Base ($)", "Status"], [
            [r[0], r[1], r[2].isoformat(), r[3], str(r[4]), r[5]] for r in rows
        ]

    if report_id in ("RPT-009", "RPT-011", "RPT-012", "RPT-013"):
        stmt = (
            select(MdmProduct.sku, MdmProduct.name_en, MdmProduct.costing_method, InvStockBalance.qty_on_hand, InvStockBalance.qty_reserved, InvStockBalance.wac_unit_cost, MdmProduct.reorder_point)
            .join(InvStockBalance, InvStockBalance.product_id == MdmProduct.id)
            .where(MdmProduct.company_id == ctx.company_id)
        )
        rows = (await db.execute(stmt)).all()
        if report_id == "RPT-013":
            rows = [r for r in rows if (r.qty_on_hand - r.qty_reserved) <= r.reorder_point]
        return ["SKU", "Product", "Method", "On Hand", "Reserved", "WAC Unit Cost", "Total Value ($)"], [
            [r.sku, r.name_en, r.costing_method, str(r.qty_on_hand), str(r.qty_reserved), str(r.wac_unit_cost), str(round_money(r.qty_on_hand * r.wac_unit_cost))] for r in rows
        ]

    if report_id == "RPT-010":
        rows = (
            await db.execute(
                select(InvStockLedger.doc_no, InvStockLedger.txn_type, MdmProduct.sku, InvStockLedger.qty_delta, InvStockLedger.total_cost_base, InvStockLedger.posted_at)
                .join(MdmProduct, MdmProduct.id == InvStockLedger.product_id)
                .where(InvStockLedger.company_id == ctx.company_id)
                .order_by(InvStockLedger.posted_at.desc())
                .limit(200)
            )
        ).all()
        return ["Doc No", "Type", "SKU", "Qty Delta", "Cost ($)", "Posted At"], [
            [r[0], r[1], r[2], str(r[3]), str(r[4]), r[5].isoformat()] for r in rows
        ]

    if report_id == "RPT-014":
        rows = (
            await db.execute(
                select(MdmProduct.sku, MdmProduct.name_en, InvCostLayer.lot_no, InvCostLayer.expiry_date, InvCostLayer.remaining_qty)
                .join(MdmProduct, MdmProduct.id == InvCostLayer.product_id)
                .where(InvCostLayer.company_id == ctx.company_id, InvCostLayer.remaining_qty > 0, InvCostLayer.expiry_date.is_not(None))
                .order_by(InvCostLayer.expiry_date.asc())
            )
        ).all()
        return ["SKU", "Product", "Lot No", "Expiry Date", "Remaining Qty"], [
            [r[0], r[1], r[2] or "-", r[3].isoformat(), str(r[4])] for r in rows
        ]

    if report_id == "RPT-015":
        rows = (
            await db.execute(
                select(AccJournalEntry.je_no, AccJournalEntry.posting_date, AccAccount.code, AccAccount.name_en, AccJournalLine.debit_base, AccJournalLine.credit_base, AccJournalLine.description)
                .join(AccJournalEntry, AccJournalEntry.id == AccJournalLine.journal_entry_id)
                .join(AccAccount, AccAccount.id == AccJournalLine.account_id)
                .where(AccJournalEntry.company_id == ctx.company_id, AccJournalEntry.status == "POSTED")
                .order_by(AccJournalEntry.posting_date.desc())
                .limit(300)
            )
        ).all()
        return ["JE No", "Date", "Account", "Account Name", "Debit ($)", "Credit ($)", "Description"], [
            [r[0], r[1].isoformat(), r[2], r[3], str(r[4]), str(r[5]), r[6]] for r in rows
        ]

    if report_id == "RPT-016":
        tb = await trial_balance(ctx=ctx, db=db)
        return ["Code", "Account Name (EN)", "Name (KM)", "Type", "Debit", "Credit"], [
            [r["code"], r["name_en"], r["name_km"], r["account_type"], r["debit"], r["credit"]] for r in tb["rows"]
        ]
    if report_id == "RPT-017":
        bs = await balance_sheet(ctx=ctx, db=db)
        return ["Metric", "Amount (Base)"], [[k, v] for k, v in bs.items()]
    if report_id == "RPT-018":
        pl = await profit_and_loss(ctx=ctx, db=db)
        return ["Metric", "Amount (Base)"], [[k, v] for k, v in pl.items()]
    if report_id == "RPT-019":
        cf = await cash_flow_statement(ctx=ctx, db=db)
        return ["Source", "Inflow ($)", "Outflow ($)", "Net Cash ($)"], [
            [r["source_type"], r["cash_inflow"], r["cash_outflow"], r["net_cash"]] for r in cf["breakdown"]
        ]

    if report_id == "RPT-020":
        today = date.today()
        invs = (await db.execute(select(SalesInvoice).where(SalesInvoice.company_id == ctx.company_id, SalesInvoice.balance_due_txn > 0))).scalars().all()
        return ["Invoice No", "Due Date", "Days Overdue", "Currency", "Open Balance", "Status"], [
            [i.doc_no, i.due_date.isoformat(), str(max(0, (today - i.due_date).days)), i.currency, str(i.balance_due_txn), i.status] for i in invs
        ]

    if report_id == "RPT-021":
        today = date.today()
        bills = (await db.execute(select(PurSupplierBill).where(PurSupplierBill.company_id == ctx.company_id, PurSupplierBill.balance_due_txn > 0))).scalars().all()
        return ["Bill No", "Due Date", "Days Overdue", "Currency", "Open Balance", "Status"], [
            [b.doc_no, b.due_date.isoformat(), str(max(0, (today - b.due_date).days)), b.currency, str(b.balance_due_txn), b.status] for b in bills
        ]

    if report_id == "RPT-022":
        banks = (await db.execute(select(AccBankAccount).where(AccBankAccount.company_id == ctx.company_id))).scalars().all()
        return ["Code", "Bank Account", "Kind", "Currency"], [[b.code, b.name_en, b.account_kind, b.currency] for b in banks]

    if report_id == "RPT-023":
        runs = (await db.execute(select(PayRun).where(PayRun.company_id == ctx.company_id))).scalars().all()
        return ["Run Code", "Period", "Gross", "NSSF EE", "NSSF ER", "ToS Tax", "Net Pay", "Status"], [
            [r.run_code, f"{r.pay_year}-{r.pay_month:02d}", str(r.total_gross_base), str(r.total_nssf_ee_base), str(r.total_nssf_er_base), str(r.total_tos_base), str(r.total_net_base), r.status]
            for r in runs
        ]

    if report_id == "RPT-024":
        emps = (await db.execute(select(HrEmployee).where(HrEmployee.company_id == ctx.company_id))).scalars().all()
        return ["Emp Code", "Name (EN)", "Name (KM)", "Position", "NSSF No", "Active"], [
            [e.emp_code, e.full_name_en, e.full_name_km, e.position_title, e.nssf_no or "-", str(e.is_active)] for e in emps
        ]

    if report_id in ("RPT-025", "RPT-026"):
        if report_id == "RPT-026":
            scheds = (await db.execute(select(FamDepreciationSchedule).where(FamDepreciationSchedule.company_id == ctx.company_id).limit(200))).scalars().all()
            if scheds:
                return ["Asset ID", "Period Date", "Depreciation ($)", "NBV ($)", "Posted"], [
                    [str(s.asset_id), s.period_date.isoformat(), str(s.depreciation_base), str(s.net_book_value_base), str(s.is_posted)] for s in scheds
                ]
        assets = (await db.execute(select(FamAsset).where(FamAsset.company_id == ctx.company_id))).scalars().all()
        return ["Asset Code", "Name", "Category", "Cost ($)", "Accum Depr ($)", "NBV ($)", "Status"], [
            [a.asset_code, a.name_en, a.category, str(a.acquisition_cost_base), str(a.accumulated_depr_base), str(round_money(a.acquisition_cost_base - a.accumulated_depr_base)), a.status] for a in assets
        ]

    if report_id == "RPT-027":
        budgets = (await db.execute(select(ExpBudget).where(ExpBudget.company_id == ctx.company_id))).scalars().all()
        return ["Budget Name", "Year", "Control Mode", "Budget ($)", "Actual ($)"], [
            [b.name, str(b.fiscal_year), b.enforcement_mode, str(b.budget_amount_base), str(b.actual_amount_base)] for b in budgets
        ]

    if report_id == "RPT-028":
        prjs = (await db.execute(select(PrjProject).where(PrjProject.company_id == ctx.company_id))).scalars().all()
        return ["Project Code", "Name", "Budget ($)", "Start Date", "Status"], [
            [p.project_code, p.name_en, str(p.budget_base), p.start_date.isoformat(), p.status] for p in prjs
        ]

    if report_id == "RPT-029":
        wos = (await db.execute(select(MfgWorkOrder).where(MfgWorkOrder.company_id == ctx.company_id))).scalars().all()
        return ["WO No", "Qty Planned", "Qty Completed", "WIP Cost ($)", "Status"], [
            [w.doc_no, str(w.planned_qty), str(w.completed_qty), str(w.total_wip_cost_base), w.status] for w in wos
        ]

    if report_id == "RPT-030":
        out_vat = (await db.execute(select(func.coalesce(func.sum(SalesInvoice.tax_amount_txn * SalesInvoice.fx_rate_to_base), 0)).where(SalesInvoice.company_id == ctx.company_id, SalesInvoice.status != "DRAFT"))).scalar_one()
        in_vat = (await db.execute(select(func.coalesce(func.sum(PurSupplierBill.tax_amount_txn * PurSupplierBill.fx_rate_to_base), 0)).where(PurSupplierBill.company_id == ctx.company_id, PurSupplierBill.status != "DRAFT"))).scalar_one()
        tos_sum = (await db.execute(select(func.coalesce(func.sum(PayRun.total_tos_base), 0)).where(PayRun.company_id == ctx.company_id, PayRun.status == "POSTED"))).scalar_one()
        nssf_sum = (await db.execute(select(func.coalesce(func.sum(PayRun.total_nssf_ee_base + PayRun.total_nssf_er_base), 0)).where(PayRun.company_id == ctx.company_id, PayRun.status == "POSTED"))).scalar_one()
        ov, iv = round_money(Decimal(str(out_vat))), round_money(Decimal(str(in_vat)))
        return ["GDT Tax Component", "Base Amount (USD)"], [
            ["Output VAT (10%)", str(ov)],
            ["Input VAT Credit", str(iv)],
            ["Net VAT Payable", str(round_money(ov - iv))],
            ["Tax on Salary (ToS)", str(round_money(Decimal(str(tos_sum))))],
            ["NSSF Contributions (EE+ER)", str(round_money(Decimal(str(nssf_sum))))],
        ]

    if report_id == "RPT-031":
        rows = (
            await db.execute(
                select(OrgBranch.code, OrgBranch.name_en, func.count(AccJournalEntry.id), func.coalesce(func.sum(AccJournalEntry.total_debit_base), 0))
                .join(AccJournalEntry, AccJournalEntry.branch_id == OrgBranch.id, isouter=True)
                .where(OrgBranch.company_id == ctx.company_id)
                .group_by(OrgBranch.code, OrgBranch.name_en)
            )
        ).all()
        return ["Branch Code", "Branch Name", "Posted Journals", "Total Debit Volume ($)"], [
            [r[0], r[1], str(r[2]), str(round_money(Decimal(str(r[3]))))] for r in rows
        ]

    if report_id == "RPT-032":
        logs = (await db.execute(select(SysAuditLog).where(SysAuditLog.company_id == ctx.company_id).order_by(SysAuditLog.created_at.desc()).limit(150))).scalars().all()
        return ["Timestamp", "Entity", "Action", "IP Address", "Row Hash"], [
            [l.created_at.isoformat(), l.entity_type, l.action, l.ip_address or "-", (l.row_hash or "-")[:16]] for l in logs
        ]

    invs = (await db.execute(select(SalesInvoice).where(SalesInvoice.company_id == ctx.company_id))).scalars().all()
    return ["Doc No", "Date", "Currency", "Subtotal", "Tax", "Total", "Balance Due", "Status"], [
        [i.doc_no, i.invoice_date.isoformat(), i.currency, str(i.subtotal_txn), str(i.tax_amount_txn), str(i.total_amount_txn), str(i.balance_due_txn), i.status]
        for i in invs
    ]


@router.get("/{report_id}/export")
async def export_report(
    report_id: str,
    fmt: str = Query(default="json", pattern="^(json|csv|xlsx|pdf)$"),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "reports.export")
    meta = next((r for r in STANDARD_REPORTS if r["id"] == report_id), None)
    if not meta:
        raise not_found("Report", report_id)

    headers, rows = await _fetch_report_rows(report_id, ctx, db)

    if fmt == "json":
        return {"report": meta, "headers": headers, "rows": rows}

    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(headers)
        writer.writerows(rows)
        return StreamingResponse(
            io.BytesIO(buf.getvalue().encode("utf-8-sig")),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{report_id}.csv"'},
        )

    if fmt == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = report_id
        ws.append([f"{meta['id']} - {meta['name_en']} ({meta['name_km']})"])
        ws["A1"].font = Font(bold=True, size=12)
        ws.append(headers)
        for col_idx in range(1, len(headers) + 1):
            ws.cell(row=2, column=col_idx).font = Font(bold=True)
        for row in rows:
            cleaned = []
            for c in row:
                if isinstance(c, str) and "." in c and c.replace(".", "", 1).lstrip("-").isdigit():
                    try:
                        cleaned.append(float(c))
                        continue
                    except Exception:
                        pass
                cleaned.append(c)
            ws.append(cleaned)
        out = io.BytesIO()
        wb.save(out)
        out.seek(0)
        return StreamingResponse(
            out,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{report_id}.xlsx"'},
        )

    html_rows = "".join(f"<tr>{''.join(f'<td>{c}</td>' for c in r)}</tr>" for r in rows)
    html_headers = "".join(f"<th>{h}</th>" for h in headers)
    html = f"""
    <html><head><meta charset="utf-8"><style>
    body {{ font-family: 'Noto Sans Khmer', 'Khmer OS', sans-serif; font-size: 11px; position: relative; }}
    .watermark {{ position: fixed; top: 40%; left: 22%; font-size: 48px; color: rgba(148,163,184,0.22); transform: rotate(-30deg); z-index: -1; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 12px; }}
    th, td {{ border: 1px solid #cbd5e1; padding: 6px; text-align: left; }}
    th {{ background: #0f172a; color: #fff; }}
    </style></head><body>
    <div class="watermark">CONFIDENTIAL</div>
    <h2>{meta['id']} — {meta['name_en']} / {meta['name_km']}</h2>
    <table><thead><tr>{html_headers}</tr></thead><tbody>{html_rows}</tbody></table>
    </body></html>
    """
    try:
        from weasyprint import HTML

        pdf_bytes = HTML(string=html).write_pdf()
        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{report_id}.pdf"'},
        )
    except Exception:
        return StreamingResponse(
            io.BytesIO(html.encode("utf-8")),
            media_type="text/html; charset=utf-8",
            headers={"Content-Disposition": f'inline; filename="{report_id}.html"'},
        )
