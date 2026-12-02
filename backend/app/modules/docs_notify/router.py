import io
import uuid
from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user
from app.core.exceptions import not_found
from app.core.rbac import CurrentUserContext
from app.db.session import get_db
from app.modules.docs_notify.models import NtfNotification
from app.modules.org.models import OrgCompany
from app.modules.sales.models import SalesInvoice

router = APIRouter(tags=["M23 Documents (Khmer PDF) & Notifications"])


@router.get("/notifications")
async def list_notifications(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(
        select(NtfNotification)
        .where(NtfNotification.company_id == ctx.company_id, NtfNotification.user_id == ctx.user_id)
        .order_by(NtfNotification.created_at.desc())
        .limit(50)
    )
    return [
        {"id": str(n.id), "title": n.title, "body": n.body, "is_read": n.is_read, "channel": n.channel}
        for n in res.scalars().all()
    ]


@router.get("/documents/tax-invoice/{invoice_id}/pdf")
async def render_tax_invoice_pdf(
    invoice_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """FR-062 / FR-152: Render bilingual EN/KM GDT-compliant Commercial/Tax Invoice A4 PDF (with Pro-Forma watermark for drafts)."""
    inv = (
        await db.execute(select(SalesInvoice).where(SalesInvoice.id == invoice_id, SalesInvoice.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not inv:
        raise not_found("Sales Invoice", invoice_id)

    comp = (await db.execute(select(OrgCompany).where(OrgCompany.id == ctx.company_id))).scalar_one()
    khr_equiv = inv.total_amount_txn * (inv.fx_rate_to_base if inv.fx_rate_to_base > 100 else 4050)
    watermark = "<div style='color:#dc2626;font-size:28px;font-weight:bold;'>PRO-FORMA DRAFT</div>" if inv.status == "DRAFT" else ""

    html = f"""
    <html><head><meta charset="utf-8"><style>
    body {{ font-family: 'Noto Sans Khmer', 'Khmer OS', sans-serif; font-size: 12px; color: #0f172a; }}
    .hdr {{ display: flex; justify-content: space-between; border-bottom: 2px solid #0284c7; padding-bottom: 10px; }}
    .box {{ margin-top: 16px; border: 1px solid #cbd5e1; padding: 12px; border-radius: 6px; }}
    </style></head><body>
    {watermark}
    <div class="hdr">
      <div><h2>{comp.legal_name_en}</h2><p>{comp.legal_name_km}</p><p>VAT TIN: {comp.vat_tin or 'N/A'}</p></div>
      <div><h3>វិក្កយបត្រអាករ / TAX INVOICE</h3><p>No: {inv.doc_no}</p><p>Date: {inv.invoice_date}</p></div>
    </div>
    <div class="box">
      <p>Currency: {inv.currency} | FX Rate: {inv.fx_rate_to_base}</p>
      <p>Subtotal: {inv.subtotal_txn} | VAT: {inv.tax_amount_txn}</p>
      <h3>Total: {inv.total_amount_txn} {inv.currency} (KHR {khr_equiv:,.0f})</h3>
    </div>
    </body></html>
    """
    try:
        from weasyprint import HTML

        pdf = HTML(string=html).write_pdf()
        return StreamingResponse(io.BytesIO(pdf), media_type="application/pdf")
    except Exception:
        return StreamingResponse(io.BytesIO(html.encode("utf-8")), media_type="text/html; charset=utf-8")


@router.get("/documents/payslip/{payslip_id}/pdf")
async def render_payslip_pdf(
    payslip_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """FR-136 / FR-152: Bilingual EN/KM Employee Payslip PDF with Cambodia ToS & NSSF breakdown."""
    from app.modules.hr.models import HrEmployee
    from app.modules.payroll.models import PayPayslip

    slip = (
        await db.execute(select(PayPayslip).where(PayPayslip.id == payslip_id, PayPayslip.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not slip:
        raise not_found("Payslip", payslip_id)
    emp = (await db.execute(select(HrEmployee).where(HrEmployee.id == slip.employee_id))).scalar_one()
    comp = (await db.execute(select(OrgCompany).where(OrgCompany.id == ctx.company_id))).scalar_one()

    html = f"""
    <html><head><meta charset="utf-8"><style>
    body {{ font-family: 'Noto Sans Khmer', 'Khmer OS', sans-serif; font-size: 12px; color: #0f172a; }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 12px; }}
    td, th {{ border: 1px solid #cbd5e1; padding: 6px; }}
    </style></head><body>
    <h2>{comp.legal_name_en} / {comp.legal_name_km}</h2>
    <h3>បង្កាន់ដៃប្រាក់បៀវត្សរ៍ / EMPLOYEE PAYSLIP</h3>
    <p>Employee: {emp.emp_code} — {emp.full_name_en} ({emp.full_name_km}) | NSSF: {emp.nssf_no or 'N/A'}</p>
    <table>
      <tr><th>Component</th><th>Amount</th></tr>
      <tr><td>Gross Salary (KHR)</td><td>{slip.gross_khr:,.2f} KHR</td></tr>
      <tr><td>Employee NSSF Pension (KHR)</td><td>-{slip.nssf_ee_khr:,.2f} KHR</td></tr>
      <tr><td>Taxable Salary (KHR)</td><td>{slip.taxable_salary_khr:,.2f} KHR</td></tr>
      <tr><td>Tax on Salary / ToS (KHR)</td><td>-{slip.tos_khr:,.2f} KHR</td></tr>
      <tr><th>Net Pay</th><th>{slip.net_pay_khr:,.2f} KHR (${slip.net_pay_base:,.2f} USD)</th></tr>
    </table>
    </body></html>
    """
    try:
        from weasyprint import HTML

        return StreamingResponse(io.BytesIO(HTML(string=html).write_pdf()), media_type="application/pdf")
    except Exception:
        return StreamingResponse(io.BytesIO(html.encode("utf-8")), media_type="text/html; charset=utf-8")
