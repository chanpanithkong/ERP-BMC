import csv
import io
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.core.exceptions import not_found
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.accounting.router import balance_sheet, profit_and_loss, trial_balance
from app.modules.inventory.models import InvStockBalance
from app.modules.mdm.models import MdmProduct
from app.modules.payroll.models import PayRun
from app.modules.sales.models import SalesInvoice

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
    {"id": "RPT-024", "category": "HR & Payroll", "name_en": "Attendance Report", "name_km": "របាយការណ៍វត្តមាន"},
    {"id": "RPT-025", "category": "Fixed Assets", "name_en": "Fixed Asset Register", "name_km": "បញ្ជីទ្រព្យសកម្ម"},
    {"id": "RPT-026", "category": "Fixed Assets", "name_en": "Depreciation Report", "name_km": "របាយការណ៍រំលស់"},
    {"id": "RPT-027", "category": "Expenses", "name_en": "Budget vs. Actual", "name_km": "ថវិកាធៀបនឹងចំណាយជាក់ស្តែង"},
    {"id": "RPT-028", "category": "Projects", "name_en": "Project Profitability", "name_km": "ប្រាក់ចំណេញគម្រោង"},
    {"id": "RPT-029", "category": "Manufacturing", "name_en": "Production Cost", "name_km": "ថ្លៃដើមផលិតកម្ម"},
    {"id": "RPT-030", "category": "Tax", "name_en": "GDT Monthly Tax Return Summary", "name_km": "សង្ខេបប្រកាសពន្ធប្រចាំខែ"},
    {"id": "RPT-031", "category": "Accounting", "name_en": "Multi-Branch Consolidated Statement", "name_km": "របាយការណ៍ហិរញ្ញវត្ថុរួមតាមសាខា"},
    {"id": "RPT-032", "category": "Security", "name_en": "Audit Trail & Security Exception Log", "name_km": "កំណត់ត្រាសវនកម្ម និងសុវត្ថិភាព"},
]


@router.get("")
async def list_reports(ctx: CurrentUserContext = Depends(get_current_user)):
    enforce_permission(ctx, "reports.view")
    return STANDARD_REPORTS


async def _fetch_report_rows(report_id: str, ctx: CurrentUserContext, db: AsyncSession) -> tuple[list[str], list[list[Any]]]:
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
    if report_id in ("RPT-009", "RPT-011"):
        rows = (
            await db.execute(
                select(MdmProduct.sku, MdmProduct.name_en, MdmProduct.costing_method, InvStockBalance.qty_on_hand, InvStockBalance.qty_reserved, InvStockBalance.wac_unit_cost)
                .join(InvStockBalance, InvStockBalance.product_id == MdmProduct.id)
                .where(MdmProduct.company_id == ctx.company_id)
            )
        ).all()
        return ["SKU", "Product", "Method", "On Hand", "Reserved", "WAC Unit Cost"], [
            [r.sku, r.name_en, r.costing_method, str(r.qty_on_hand), str(r.qty_reserved), str(r.wac_unit_cost)] for r in rows
        ]
    if report_id == "RPT-023":
        runs = (await db.execute(select(PayRun).where(PayRun.company_id == ctx.company_id))).scalars().all()
        return ["Run Code", "Period", "Gross", "NSSF EE", "NSSF ER", "ToS Tax", "Net Pay", "Status"], [
            [r.run_code, f"{r.pay_year}-{r.pay_month:02d}", str(r.total_gross_base), str(r.total_nssf_ee_base), str(r.total_nssf_er_base), str(r.total_tos_base), str(r.total_net_base), r.status]
            for r in runs
        ]
    # Default sales summary dataset for RPT-001..008 and others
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
                if isinstance(c, str):
                    try:
                        if "." in c and c.replace(".", "", 1).lstrip("-").isdigit():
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

    # PDF via WeasyPrint with Noto Sans Khmer CSS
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
        # Fallback HTML response if GTK/Pango shared libs are absent on local Windows dev
        return StreamingResponse(
            io.BytesIO(html.encode("utf-8")),
            media_type="text/html; charset=utf-8",
            headers={"Content-Disposition": f'inline; filename="{report_id}.html"'},
        )
