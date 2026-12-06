"""Cambodia GDT Tax Returns Engine & Bilingual PDF Generator (P101 VAT, P102 ToS, WHT, PToI 1%, Annual ToI)."""

import calendar
import io
import uuid
from datetime import date
from decimal import Decimal
from typing import Optional

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, round_money
from app.core.deps import get_current_user
from app.core.exceptions import bad_request, not_found
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.accounting.models import (
    AccAccount,
    AccCambodiaTaxFiling,
    AccJournalEntry,
    AccJournalLine,
    AccTaxLedgerEntry,
)
from app.modules.org.models import OrgCompany
from app.modules.payroll.models import PayPayslip, PayRun
from app.modules.purchasing.models import PurSupplierBill
from app.modules.sales.models import SalesInvoice

router = APIRouter(tags=["Cambodia GDT Statutory Tax Forms"])

GDT_FORM_META = {
    "P101_VAT": {
        "code": "P101",
        "title_en": "Monthly Value Added Tax Return (P 101)",
        "title_km": "លិខិតប្រកាសពន្ធលើតម្លៃបន្ថែមប្រចាំខែ (ទម្រង់ P 101)",
    },
    "P102_TOS": {
        "code": "P102",
        "title_en": "Monthly Tax on Salary & NSSF Return (P 102)",
        "title_km": "លិខិតប្រកាសពន្ធលើប្រាក់បៀវត្ស និង ប.ស.ស. (ទម្រង់ P 102)",
    },
    "WHT_RETURN": {
        "code": "WHT",
        "title_en": "Monthly Withholding Tax Return (Art. 25/26)",
        "title_km": "លិខិតប្រកាសពន្ធកាត់ទុកប្រចាំខែ (មាត្រា ២៥/២៦)",
    },
    "PTOI_1PCT": {
        "code": "PToI",
        "title_en": "Monthly Prepayment of Tax on Income (1%)",
        "title_km": "លិខិតប្រកាសប្រាក់រំដោះពន្ធលើប្រាក់ចំណូល (១%)",
    },
    "TOI_ANNUAL": {
        "code": "ToI",
        "title_en": "Annual Tax on Income Return (20% CIT vs 1% Minimum Tax)",
        "title_km": "លិខិតប្រកាសពន្ធលើប្រាក់ចំណូលប្រចាំឆ្នាំ (២០%)",
    },
}


class ComputeTaxFormRequest(BaseModel):
    form_code: str = "P101_VAT"
    tax_year: int = 2026
    tax_month: Optional[int] = 1
    fx_rate_khr: Decimal = Decimal("4050.0000")
    notes: str = ""


def _period_bounds(year: int, month: Optional[int]) -> tuple[date, date]:
    if month is None:
        return date(year, 1, 1), date(year, 12, 31)
    if not 1 <= month <= 12:
        raise bad_request("tax_month must be between 1 and 12")
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last_day)


def _serialize_filing(f: AccCambodiaTaxFiling) -> dict:
    meta = GDT_FORM_META.get(f.form_code, {})
    return {
        "id": str(f.id),
        "form_code": f.form_code,
        "gdt_code": meta.get("code", f.form_code),
        "title_en": meta.get("title_en", f.form_code),
        "title_km": meta.get("title_km", f.form_code),
        "tax_year": f.tax_year,
        "tax_month": f.tax_month,
        "status": f.status,
        "filing_date": f.filing_date.isoformat(),
        "taxable_sales_base": str(f.taxable_sales_base),
        "output_vat_base": str(f.output_vat_base),
        "input_vat_base": str(f.input_vat_base),
        "net_vat_payable_base": str(f.net_vat_payable_base),
        "wht_tax_base": str(f.wht_tax_base),
        "tos_tax_khr": str(f.tos_tax_khr),
        "ptoi_base": str(f.ptoi_base),
        "total_tax_due_base": str(f.total_tax_due_base),
        "total_tax_due_khr": str(f.total_tax_due_khr),
        "fx_rate_khr": str(f.fx_rate_khr),
        "line_items": f.line_items,
        "notes": f.notes,
    }


@router.get("/accounting/tax-forms/catalog")
async def gdt_form_catalog(ctx: CurrentUserContext = Depends(get_current_user)):
    enforce_permission(ctx, "accounting.view")
    return [{"form_code": k, **v} for k, v in GDT_FORM_META.items()]


@router.get("/accounting/tax-forms")
async def list_gdt_tax_filings(
    tax_year: Optional[int] = None,
    form_code: Optional[str] = None,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "accounting.view")
    stmt = select(AccCambodiaTaxFiling).where(AccCambodiaTaxFiling.company_id == ctx.company_id)
    if tax_year:
        stmt = stmt.where(AccCambodiaTaxFiling.tax_year == tax_year)
    if form_code:
        stmt = stmt.where(AccCambodiaTaxFiling.form_code == form_code)
    rows = (await db.execute(stmt.order_by(AccCambodiaTaxFiling.tax_year.desc(), AccCambodiaTaxFiling.tax_month.desc(), AccCambodiaTaxFiling.created_at.desc()))).scalars().all()
    return [_serialize_filing(f) for f in rows]


@router.post("/accounting/tax-forms/compute", status_code=201)
async def compute_gdt_tax_filing(
    payload: ComputeTaxFormRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Compute Cambodia GDT tax return directly from posted Sales Invoices, Vendor Bills, Tax Ledger, Payroll, and GL."""
    enforce_permission(ctx, "accounting.create")
    if payload.form_code not in GDT_FORM_META:
        raise bad_request(f"Unsupported Cambodia GDT form_code: {payload.form_code}")

    effective_month = None if payload.form_code == "TOI_ANNUAL" else (payload.tax_month or 1)
    start_dt, end_dt = _period_bounds(payload.tax_year, effective_month)
    fx = payload.fx_rate_khr if payload.fx_rate_khr > Decimal("0") else Decimal("4050.0000")

    invoices = (
        await db.execute(
            select(SalesInvoice).where(
                SalesInvoice.company_id == ctx.company_id,
                SalesInvoice.invoice_date >= start_dt,
                SalesInvoice.invoice_date <= end_dt,
                SalesInvoice.status != "CANCELLED",
            )
        )
    ).scalars().all()
    bills = (
        await db.execute(
            select(PurSupplierBill).where(
                PurSupplierBill.company_id == ctx.company_id,
                PurSupplierBill.bill_date >= start_dt,
                PurSupplierBill.bill_date <= end_dt,
                PurSupplierBill.status != "CANCELLED",
            )
        )
    ).scalars().all()
    tax_entries = (
        await db.execute(
            select(AccTaxLedgerEntry).where(
                AccTaxLedgerEntry.company_id == ctx.company_id,
                AccTaxLedgerEntry.posting_date >= start_dt,
                AccTaxLedgerEntry.posting_date <= end_dt,
            )
        )
    ).scalars().all()

    taxable_sales = round_money(
        sum((inv.subtotal_txn * (inv.fx_rate_to_base if inv.fx_rate_to_base > 0 else Decimal("1")) for inv in invoices), ZERO_MONEY)
    )
    output_vat = round_money(
        sum((inv.tax_amount_txn * (inv.fx_rate_to_base if inv.fx_rate_to_base > 0 else Decimal("1")) for inv in invoices), ZERO_MONEY)
    )
    taxable_purchases = round_money(
        sum((b.subtotal_txn * (b.fx_rate_to_base if b.fx_rate_to_base > 0 else Decimal("1")) for b in bills), ZERO_MONEY)
    )
    input_vat = round_money(
        sum((b.tax_amount_txn * (b.fx_rate_to_base if b.fx_rate_to_base > 0 else Decimal("1")) for b in bills), ZERO_MONEY)
    )
    wht_ledger_amt = round_money(sum((e.tax_amount_base for e in tax_entries if e.tax_type == "WHT"), ZERO_MONEY))

    net_vat = round_money(max(ZERO_MONEY, output_vat - input_vat))
    vat_credit_carry = round_money(max(ZERO_MONEY, input_vat - output_vat))

    tos_khr = Decimal("0.00")
    nssf_ee_khr = Decimal("0.00")
    nssf_er_khr = Decimal("0.00")
    gross_sal_khr = Decimal("0.00")
    payslip_cnt = 0
    if effective_month is not None:
        runs = (
            await db.execute(
                select(PayRun).where(
                    PayRun.company_id == ctx.company_id,
                    PayRun.pay_year == payload.tax_year,
                    PayRun.pay_month == effective_month,
                )
            )
        ).scalars().all()
        run_ids = [r.id for r in runs]
        if run_ids:
            slips = (
                await db.execute(select(PayPayslip).where(PayPayslip.payroll_run_id.in_(run_ids)))
            ).scalars().all()
            payslip_cnt = len(slips)
            gross_sal_khr = round(sum((s.gross_khr for s in slips), Decimal("0.00")), 2)
            tos_khr = round(sum((s.tos_khr for s in slips), Decimal("0.00")), 2)
            nssf_ee_khr = round(sum((s.nssf_ee_khr for s in slips), Decimal("0.00")), 2)
            nssf_er_khr = round(sum((s.nssf_er_khr for s in slips), Decimal("0.00")), 2)

    ptoi_1pct = round_money(taxable_sales * Decimal("0.01"))

    wht_15 = round_money(wht_ledger_amt if wht_ledger_amt > ZERO_MONEY else taxable_purchases * Decimal("0.02"))
    total_due_base = ZERO_MONEY
    total_due_khr = Decimal("0.00")
    boxes: list[dict] = []

    if payload.form_code == "P101_VAT":
        total_due_base = net_vat
        total_due_khr = round(total_due_base * fx, 2)
        boxes = [
            {"box": "Box 05", "label_en": "Taxable Sales (10% Standard Rated)", "label_km": "ការផ្គត់ផ្គង់ជាប់អាករ (១០%)", "amount_usd": str(taxable_sales), "amount_khr": f"{taxable_sales * fx:.2f}"},
            {"box": "Box 06", "label_en": "Output VAT (10%)", "label_km": "អាករលើតម្លៃបន្ថែមលើធាតុចេញ (Output VAT)", "amount_usd": str(output_vat), "amount_khr": f"{output_vat * fx:.2f}"},
            {"box": "Box 09", "label_en": "Taxable Domestic Purchases", "label_km": "ការទិញក្នុងស្រុកជាប់អាករ", "amount_usd": str(taxable_purchases), "amount_khr": f"{taxable_purchases * fx:.2f}"},
            {"box": "Box 10", "label_en": "Creditable Input VAT (10%)", "label_km": "អាករលើតម្លៃបន្ថែមលើធាតុចូល (Input VAT)", "amount_usd": str(input_vat), "amount_khr": f"{input_vat * fx:.2f}"},
            {"box": "Box 13", "label_en": "Net VAT Payable", "label_km": "អាករលើតម្លៃបន្ថែមត្រូវបង់", "amount_usd": str(net_vat), "amount_khr": f"{net_vat * fx:.2f}"},
            {"box": "Box 14", "label_en": "VAT Excess Credit Carryforward", "label_km": "ឥណទានអាករយោងទៅមុខ", "amount_usd": str(vat_credit_carry), "amount_khr": f"{vat_credit_carry * fx:.2f}"},
        ]
    elif payload.form_code == "P102_TOS":
        total_due_khr = round(tos_khr + nssf_ee_khr + nssf_er_khr, 2)
        total_due_base = round_money(total_due_khr / fx)
        boxes = [
            {"box": "Sec A", "label_en": f"Resident Employees Covered ({payslip_cnt})", "label_km": f"ចំនួននិយោជិតនិវាសនជន ({payslip_cnt} នាក់)", "amount_usd": str(round_money(gross_sal_khr / fx)), "amount_khr": f"{gross_sal_khr:.2f}"},
            {"box": "Sec B", "label_en": "Tax on Salary Withheld (ToS Brackets)", "label_km": "ពន្ធលើប្រាក់បៀវត្សកាត់ទុក (ToS)", "amount_usd": str(round_money(tos_khr / fx)), "amount_khr": f"{tos_khr:.2f}"},
            {"box": "NSSF EE", "label_en": "NSSF Employee Pension (2%)", "label_km": "ភាគទាន ប.ស.ស. និយោជិត (២%)", "amount_usd": str(round_money(nssf_ee_khr / fx)), "amount_khr": f"{nssf_ee_khr:.2f}"},
            {"box": "NSSF ER", "label_en": "NSSF Employer Contribution (Occ + Health + Pension)", "label_km": "ភាគទាន ប.ស.ស. និយោជក", "amount_usd": str(round_money(nssf_er_khr / fx)), "amount_khr": f"{nssf_er_khr:.2f}"},
        ]
    elif payload.form_code == "WHT_RETURN":
        total_due_base = wht_15
        total_due_khr = round(total_due_base * fx, 2)
        boxes = [
            {"box": "Art 25.1", "label_en": "Resident Services (15% WHT Base)", "label_km": "សេវាកម្មនិវាសនជន (១៥%)", "amount_usd": str(wht_15), "amount_khr": f"{wht_15 * fx:.2f}"},
            {"box": "Art 25.2", "label_en": "Rental / Movable Property (10% WHT)", "label_km": "ឈ្នួលអចលនទ្រព្យ (១០%)", "amount_usd": "0.0000", "amount_khr": "0.00"},
            {"box": "Art 26", "label_en": "Non-Resident Payment (14% WHT)", "label_km": "ការទូទាត់ជូនអនិវាសនជន (១៤%)", "amount_usd": "0.0000", "amount_khr": "0.00"},
        ]
    elif payload.form_code == "PTOI_1PCT":
        total_due_base = ptoi_1pct
        total_due_khr = round(total_due_base * fx, 2)
        boxes = [
            {"box": "Box 01", "label_en": "Monthly Revenue Inclusive Base (Excl. VAT)", "label_km": "ចំណូលសរុបប្រចាំខែ (មិនរួម VAT)", "amount_usd": str(taxable_sales), "amount_khr": f"{taxable_sales * fx:.2f}"},
            {"box": "Box 02", "label_en": "Prepayment of Tax on Income (1% Rate)", "label_km": "ប្រាក់រំដោះពន្ធលើប្រាក់ចំណូល (អត្រា ១%)", "amount_usd": str(ptoi_1pct), "amount_khr": f"{ptoi_1pct * fx:.2f}"},
        ]
    else:  # TOI_ANNUAL
        gl_rows = (
            await db.execute(
                select(AccAccount.account_type, AccJournalLine.debit_base, AccJournalLine.credit_base)
                .join(AccAccount, AccAccount.id == AccJournalLine.account_id)
                .join(AccJournalEntry, AccJournalEntry.id == AccJournalLine.journal_entry_id)
                .where(
                    AccJournalEntry.company_id == ctx.company_id,
                    AccJournalEntry.posting_date >= start_dt,
                    AccJournalEntry.posting_date <= end_dt,
                    AccJournalEntry.status == "POSTED",
                )
            )
        ).all()
        annual_rev = ZERO_MONEY
        annual_exp = ZERO_MONEY
        for acc_type, deb, cred in gl_rows:
            if acc_type == "REVENUE":
                annual_rev = round_money(annual_rev + (cred - deb))
            elif acc_type in ("COGS", "EXPENSE"):
                annual_exp = round_money(annual_exp + (deb - cred))
        accounting_profit = round_money(annual_rev - annual_exp)
        cit_20 = round_money(max(ZERO_MONEY, accounting_profit * Decimal("0.20")))
        min_tax_1 = round_money(max(annual_rev, taxable_sales) * Decimal("0.01"))
        gross_annual_tax = max(cit_20, min_tax_1)
        prior_ptoi = round_money(taxable_sales * Decimal("0.01"))
        net_cit_payable = round_money(max(ZERO_MONEY, gross_annual_tax - prior_ptoi))
        total_due_base = net_cit_payable
        total_due_khr = round(total_due_base * fx, 2)
        boxes = [
            {"box": "Line A", "label_en": "Annual GL Revenue", "label_km": "ចំណូលសរុបប្រចាំឆ្នាំ", "amount_usd": str(annual_rev), "amount_khr": f"{annual_rev * fx:.2f}"},
            {"box": "Line B", "label_en": "Annual GL COGS & Deductible Expenses", "label_km": "ថ្លៃដើម និងចំណាយសរុបប្រចាំឆ្នាំ", "amount_usd": str(annual_exp), "amount_khr": f"{annual_exp * fx:.2f}"},
            {"box": "Line C", "label_en": "Taxable Profit (Loss)", "label_km": "ប្រាក់ចំណេញជាប់ពន្ធ", "amount_usd": str(accounting_profit), "amount_khr": f"{accounting_profit * fx:.2f}"},
            {"box": "Line D1", "label_en": "Tax on Income @ 20% Standard Rate", "label_km": "ពន្ធលើប្រាក់ចំណូល (អត្រា ២០%)", "amount_usd": str(cit_20), "amount_khr": f"{cit_20 * fx:.2f}"},
            {"box": "Line D2", "label_en": "Minimum Tax @ 1% of Annual Turnover", "label_km": "ពន្ធអប្បបរមា (១% នៃផលរបរ)", "amount_usd": str(min_tax_1), "amount_khr": f"{min_tax_1 * fx:.2f}"},
            {"box": "Line E", "label_en": "Less: Prior Monthly PToI (1%) Credits", "label_km": "ដក៖ ប្រាក់រំដោះពន្ធ ១% បានបង់រួច", "amount_usd": str(prior_ptoi), "amount_khr": f"{prior_ptoi * fx:.2f}"},
            {"box": "Line F", "label_en": "Net Annual CIT Payable (Refund)", "label_km": "ពន្ធលើប្រាក់ចំណូលត្រូវបង់សុទ្ធប្រចាំឆ្នាំ", "amount_usd": str(net_cit_payable), "amount_khr": f"{net_cit_payable * fx:.2f}"},
        ]

    filing = AccCambodiaTaxFiling(
        company_id=ctx.company_id,
        form_code=payload.form_code,
        tax_year=payload.tax_year,
        tax_month=effective_month,
        status="DRAFT",
        filing_date=end_dt,
        taxable_sales_base=taxable_sales,
        output_vat_base=output_vat,
        input_vat_base=input_vat,
        net_vat_payable_base=net_vat,
        wht_tax_base=wht_15,
        tos_tax_khr=tos_khr,
        ptoi_base=ptoi_1pct,
        total_tax_due_base=total_due_base,
        total_tax_due_khr=total_due_khr,
        fx_rate_khr=fx,
        line_items={"boxes": boxes, "invoice_count": len(invoices), "bill_count": len(bills), "payslip_count": payslip_cnt},
        notes=payload.notes or f"Generated for period {payload.tax_year}{f'-{effective_month:02d}' if effective_month else ''}",
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(filing)
    await db.commit()
    await db.refresh(filing)
    return _serialize_filing(filing)


@router.post("/accounting/tax-forms/{filing_id}/submit")
async def submit_gdt_tax_filing(
    filing_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "accounting.post")
    filing = (
        await db.execute(select(AccCambodiaTaxFiling).where(AccCambodiaTaxFiling.id == filing_id, AccCambodiaTaxFiling.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not filing:
        raise not_found("Cambodia Tax Filing", filing_id)
    filing.status = "SUBMITTED"
    filing.updated_by = ctx.user_id
    await db.commit()
    return _serialize_filing(filing)


@router.post("/accounting/tax-forms/{filing_id}/mark-paid")
async def mark_paid_gdt_tax_filing(
    filing_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "accounting.post")
    filing = (
        await db.execute(select(AccCambodiaTaxFiling).where(AccCambodiaTaxFiling.id == filing_id, AccCambodiaTaxFiling.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not filing:
        raise not_found("Cambodia Tax Filing", filing_id)
    filing.status = "PAID"
    filing.updated_by = ctx.user_id
    await db.commit()
    return _serialize_filing(filing)


@router.get("/accounting/tax-forms/{filing_id}/pdf")
async def render_gdt_tax_form_pdf(
    filing_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Render official Cambodia GDT bilingual (EN / KM) Tax Declaration Form PDF."""
    enforce_permission(ctx, "accounting.view")
    filing = (
        await db.execute(select(AccCambodiaTaxFiling).where(AccCambodiaTaxFiling.id == filing_id, AccCambodiaTaxFiling.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not filing:
        raise not_found("Cambodia Tax Filing", filing_id)
    comp = (await db.execute(select(OrgCompany).where(OrgCompany.id == ctx.company_id))).scalar_one()
    meta = GDT_FORM_META.get(filing.form_code, {})
    boxes = (filing.line_items or {}).get("boxes", [])
    rows_html = "".join(
        f"<tr><td style='font-weight:bold'>{b.get('box')}</td>"
        f"<td>{b.get('label_km')}<br/><small style='color:#475569'>{b.get('label_en')}</small></td>"
        f"<td style='text-align:right;font-family:monospace'>${Decimal(b.get('amount_usd', '0')):,.2f}</td>"
        f"<td style='text-align:right;font-family:monospace'>{Decimal(b.get('amount_khr', '0')):,.0f} ៛</td></tr>"
        for b in boxes
    )
    period_str = f"{filing.tax_year}-{filing.tax_month:02d}" if filing.tax_month else f"{filing.tax_year} (Annual)"

    html = f"""
    <html><head><meta charset="utf-8"><style>
    body {{ font-family: 'Noto Sans Khmer', 'Khmer OS', sans-serif; font-size: 11px; color: #0f172a; margin: 24px; }}
    .hdr {{ text-align: center; border-bottom: 2px solid #1e3a8a; padding-bottom: 10px; margin-bottom: 14px; }}
    .meta {{ width: 100%; margin-bottom: 12px; border-collapse: collapse; }}
    .meta td {{ padding: 4px 6px; border: 1px solid #cbd5e1; }}
    table.lines {{ width: 100%; border-collapse: collapse; }}
    table.lines th, table.lines td {{ border: 1px solid #94a3b8; padding: 6px 8px; }}
    table.lines th {{ background: #eff6ff; text-align: left; }}
    .total {{ margin-top: 14px; padding: 10px; background: #f8fafc; border: 1px solid #1e3a8a; text-align: right; }}
    </style></head><body>
    <div class="hdr">
      <div style="font-size:13px;font-weight:bold;">ព្រះរាជាណាចក្រកម្ពុជា · អគ្គនាយកដ្ឋានពន្ធដារ (GDT)</div>
      <div style="font-size:15px;font-weight:bold;color:#1e3a8a;margin-top:4px;">{meta.get('title_km', filing.form_code)}</div>
      <div style="font-size:12px;color:#334155;">{meta.get('title_en', filing.form_code)}</div>
    </div>
    <table class="meta">
      <tr><td><strong>Taxpayer / អ្នកជាប់ពន្ធ:</strong> {comp.legal_name_en} / {comp.legal_name_km}</td><td><strong>VAT TIN / លេខអត្តសញ្ញាណកម្មសារពើពន្ធ:</strong> {comp.vat_tin or 'K001-901600001'}</td></tr>
      <tr><td><strong>Tax Period / ការិយបរិច្ឆេទពន្ធ:</strong> {period_str}</td><td><strong>Status / ស្ថានភាព:</strong> {filing.status} · FX 1 USD = {filing.fx_rate_khr:,.0f} KHR</td></tr>
    </table>
    <table class="lines">
      <thead><tr><th>Box / ប្រអប់</th><th>Tax Line Description / បរិយាយពន្ធ</th><th style="text-align:right">USD</th><th style="text-align:right">KHR (រៀល)</th></tr></thead>
      <tbody>{rows_html}</tbody>
    </table>
    <div class="total">
      <div><strong>ពន្ធសរុបត្រូវបង់ / Total Tax Payable:</strong> ${filing.total_tax_due_base:,.2f} USD · <strong>{filing.total_tax_due_khr:,.0f} KHR</strong></div>
    </div>
    </body></html>
    """
    try:
        from weasyprint import HTML

        return StreamingResponse(
            io.BytesIO(HTML(string=html).write_pdf()),
            media_type="application/pdf",
            headers={"Content-Disposition": f'inline; filename="GDT-{filing.form_code}-{period_str}.pdf"'},
        )
    except Exception:
        return StreamingResponse(io.BytesIO(html.encode("utf-8")), media_type="text/html; charset=utf-8")
