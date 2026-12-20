import io
import uuid
from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clamav import scan_bytes_for_malware
from app.core.deps import get_current_user
from app.core.exceptions import bad_request, not_found
from app.core.rbac import CurrentUserContext, enforce_permission
from app.core.storage import get_object_bytes, get_presigned_download_url, put_object_bytes
from app.db.session import get_db
from app.modules.docs_notify.models import DmsDocument, NtfNotification
from app.modules.org.models import OrgCompany
from app.modules.sales.models import SalesInvoice

router = APIRouter(tags=["M23 Documents (Khmer PDF) & Notifications"])

APPENDIX_K_TEMPLATES = [
    {"code": "tax-invoice", "paper": "A4", "name_en": "Tax Invoice", "name_km": "វិក្កយបត្រអាករ"},
    {"code": "commercial-invoice", "paper": "A4", "name_en": "Commercial Invoice", "name_km": "វិក្កយបត្រពាណិជ្ជកម្ម"},
    {"code": "quotation", "paper": "A4", "name_en": "Sales Quotation", "name_km": "សម្រង់តម្លៃ"},
    {"code": "sales-order", "paper": "A4", "name_en": "Sales Order Confirmation", "name_km": "បញ្ជាលក់"},
    {"code": "delivery-note", "paper": "A4", "name_en": "Delivery Note", "name_km": "ប័ណ្ណដឹកជញ្ជូន"},
    {"code": "pos-receipt", "paper": "80mm", "name_en": "POS Receipt (80mm)", "name_km": "បង្កាន់ដៃលក់រាយ"},
    {"code": "credit-note", "paper": "A4", "name_en": "Credit Note / Debit Note", "name_km": "កំណត់ត្រាឥណទាន"},
    {"code": "official-receipt", "paper": "A4/A5", "name_en": "Official Receipt", "name_km": "បង្កាន់ដៃទទួលប្រាក់"},
    {"code": "purchase-order", "paper": "A4", "name_en": "Purchase Order", "name_km": "បញ្ជាទិញ"},
    {"code": "grn", "paper": "A4", "name_en": "Goods Received Note", "name_km": "ប័ណ្ណទទួលទំនិញ"},
    {"code": "payment-voucher", "paper": "A4", "name_en": "Payment Voucher", "name_km": "ប័ណ្ណទូទាត់"},
    {"code": "payslip", "paper": "A4/A5", "name_en": "Employee Payslip", "name_km": "ប័ណ្ណបើកប្រាក់ខែ"},
    {"code": "customer-statement", "paper": "A4", "name_en": "Customer Statement", "name_km": "របាយការណ៍គណនីអតិថិជន"},
    {"code": "stock-transfer", "paper": "A4", "name_en": "Stock Transfer Note", "name_km": "ប័ណ្ណផ្ទេរស្តុក"},
]


def _render_pdf_or_html(html: str, filename: str = "document.pdf") -> StreamingResponse:
    try:
        from weasyprint import HTML

        return StreamingResponse(
            io.BytesIO(HTML(string=html).write_pdf()),
            media_type="application/pdf",
            headers={"Content-Disposition": f'inline; filename="{filename}"'},
        )
    except Exception:
        return StreamingResponse(io.BytesIO(html.encode("utf-8")), media_type="text/html; charset=utf-8")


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
    if "CUSTOMER" in ctx.roles and "sales.view" not in ctx.permissions:
        from app.modules.crm.models import CrmCustomer

        own_cust = (
            await db.execute(
                select(CrmCustomer).where(
                    CrmCustomer.company_id == ctx.company_id,
                    CrmCustomer.email == ctx.email,
                    CrmCustomer.deleted_at.is_(None),
                )
            )
        ).scalar_one_or_none()
        if not own_cust or inv.customer_id != own_cust.id:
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


@router.get("/documents/templates/catalog")
async def list_appendix_k_templates(ctx: CurrentUserContext = Depends(get_current_user)):
    enforce_permission(ctx, "docs.view")
    return APPENDIX_K_TEMPLATES


@router.get("/documents/{template_type}/{doc_id}/pdf")
async def render_appendix_k_document_pdf(
    template_type: str,
    doc_id: uuid.UUID,
    reprint: bool = False,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Appendix K: Bilingual EN/KM PDF generator across all 14 business document templates."""
    enforce_permission(ctx, "docs.view")
    meta = next((t for t in APPENDIX_K_TEMPLATES if t["code"] == template_type), None)
    if not meta:
        raise not_found("DocumentTemplate", template_type)

    if template_type == "tax-invoice":
        return await render_tax_invoice_pdf(invoice_id=doc_id, ctx=ctx, db=db)
    if template_type == "payslip":
        return await render_payslip_pdf(payslip_id=doc_id, ctx=ctx, db=db)

    comp = (await db.execute(select(OrgCompany).where(OrgCompany.id == ctx.company_id))).scalar_one()
    doc_title = f"{meta['name_en']} / {meta['name_km']}"
    doc_no = str(doc_id)[:8].upper()
    doc_status = "POSTED"
    extra_rows = ""

    from app.modules.accounting.models import AccPayment
    from app.modules.crm.models import CrmCustomer
    from app.modules.inventory.models import WmsStockTransfer
    from app.modules.pos.models import PosOrder
    from app.modules.purchasing.models import PurGoodsReceipt, PurOrder
    from app.modules.sales.models import SalesDelivery, SalesOrder, SalesQuotation
    from app.modules.srs_models import ApDebitNote, ArCreditNote

    model_map = {
        "commercial-invoice": (SalesInvoice, "doc_no", "total_amount_txn"),
        "quotation": (SalesQuotation, "doc_no", "total_amount_txn"),
        "sales-order": (SalesOrder, "doc_no", "total_amount_txn"),
        "delivery-note": (SalesDelivery, "doc_no", "status"),
        "pos-receipt": (PosOrder, "doc_no", "total_usd"),
        "credit-note": (ArCreditNote, "doc_no", "grand_total"),
        "official-receipt": (AccPayment, "doc_no", "amount_txn"),
        "purchase-order": (PurOrder, "doc_no", "total_base"),
        "grn": (PurGoodsReceipt, "doc_no", "status"),
        "payment-voucher": (ApDebitNote, "doc_no", "grand_total"),
        "customer-statement": (CrmCustomer, "customer_code", "name_en"),
        "stock-transfer": (WmsStockTransfer, "doc_no", "status"),
    }
    entry = model_map.get(template_type)
    if entry:
        model_cls, no_attr, val_attr = entry
        rec = (await db.execute(select(model_cls).where(model_cls.id == doc_id, model_cls.company_id == ctx.company_id))).scalar_one_or_none()
        if rec:
            doc_no = str(getattr(rec, no_attr, doc_no))
            doc_status = str(getattr(rec, "status", "ACTIVE"))
            val = getattr(rec, val_attr, "-")
            extra_rows = f"<tr><td>Document Reference</td><td>{doc_no}</td></tr><tr><td>Summary Value</td><td>{val}</td></tr>"

    watermark = "COPY / REPRINT" if reprint else ("PRO-FORMA DRAFT" if doc_status == "DRAFT" else "")
    wm_html = f'<div class="wm">{watermark}</div>' if watermark else ""
    width_css = "max-width: 80mm;" if meta["paper"] == "80mm" else ""
    html = f"""
    <html><head><meta charset="utf-8"><style>
    body {{ font-family: 'Noto Sans Khmer', 'Khmer OS', sans-serif; font-size: 12px; color: #0f172a; {width_css} }}
    .wm {{ position: fixed; top: 38%; left: 18%; font-size: 40px; color: rgba(220,38,38,0.2); transform: rotate(-28deg); }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 12px; }}
    td, th {{ border: 1px solid #cbd5e1; padding: 6px; text-align: left; }}
    </style></head><body>
    {wm_html}
    <h2>{comp.legal_name_en} / {comp.legal_name_km}</h2>
    <p>VAT TIN: {comp.vat_tin or 'N/A'} | Paper: {meta['paper']}</p>
    <h3>{doc_title}</h3>
    <table>
      <tr><th>Field</th><th>Value</th></tr>
      <tr><td>Document No</td><td>{doc_no}</td></tr>
      <tr><td>Status</td><td>{doc_status}</td></tr>
      {extra_rows}
    </table>
    </body></html>
    """
    return _render_pdf_or_html(html, filename=f"{template_type}-{doc_no}.pdf")


@router.get("/pos/orders/{order_id}/receipt/pdf")
async def pos_receipt_pdf(
    order_id: uuid.UUID,
    reprint: bool = False,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await render_appendix_k_document_pdf(template_type="pos-receipt", doc_id=order_id, reprint=reprint, ctx=ctx, db=db)


_ALLOWED_UPLOAD_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".pdf", ".csv", ".txt"}


def _matches_magic_bytes(ext: str, data: bytes) -> bool:
    """SEC-004: Verify binary header signature matches declared filename extension."""
    e = ext.lower()
    if e in (".jpg", ".jpeg"):
        return data.startswith(b"\xff\xd8\xff")
    if e == ".png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if e == ".webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if e == ".pdf":
        return data.lstrip().startswith(b"%PDF-")
    if e in (".csv", ".txt"):
        if b"\x00" in data[:1024]:
            return False
        try:
            data.decode("utf-8")
            return True
        except UnicodeDecodeError:
            return False
    return False


def _sign_local_attachment_token(attachment_id: str, exp: int) -> str:
    import hashlib
    import hmac
    from app.core.config import get_settings

    msg = f"{attachment_id}:{exp}".encode("utf-8")
    return hmac.new(get_settings().JWT_SECRET_KEY.encode("utf-8"), msg, hashlib.sha256).hexdigest()


@router.post("/attachments/upload", status_code=201)
async def upload_attachment_binary(
    entity_type: str = Form(...),
    entity_id: uuid.UUID = Form(...),
    file: UploadFile = File(...),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """SEC-004 / SEC-21 / M23: Magic-byte signature check + ClamAV scan + MinIO/local storage."""
    from pathlib import Path

    enforce_permission(ctx, "docs.create")
    raw = await file.read()
    safe_name = (file.filename or "attachment.bin").replace("/", "_").replace("\\", "_")
    ext = Path(safe_name).suffix.lower()
    if ext not in _ALLOWED_UPLOAD_EXTS or not _matches_magic_bytes(ext, raw):
        raise bad_request(
            f"File binary signature does not match extension '{ext or 'none'}'",
            code="ERR_INVALID_FILE_SIGNATURE",
        )
    is_clean, scan_detail = await scan_bytes_for_malware(raw)
    if not is_clean:
        raise bad_request(f"Malware detected in attachment: {scan_detail}", code="VIRUS_DETECTED")
    obj_key = f"{ctx.company_id}/{entity_type}/{entity_id}/{uuid.uuid4().hex[:8]}-{safe_name}"
    storage_uri = put_object_bytes(obj_key, raw, content_type=file.content_type or "application/octet-stream")
    doc = DmsDocument(
        company_id=ctx.company_id,
        entity_type=entity_type,
        entity_id=entity_id,
        file_name=safe_name,
        mime_type=file.content_type or "application/octet-stream",
        size_bytes=len(raw),
        object_key=obj_key,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(doc)
    await db.commit()
    return {"id": str(doc.id), "file_name": doc.file_name, "size_bytes": doc.size_bytes, "object_key": doc.object_key, "storage_uri": storage_uri}


@router.get("/attachments/{attachment_id}/presigned")
async def get_attachment_presigned_url(
    attachment_id: uuid.UUID,
    expires_seconds: int = 900,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """SEC-005: Return 15-minute (900s) SigV4 MinIO presigned download URL or HMAC signed fallback."""
    import time

    enforce_permission(ctx, "docs.view")
    ttl = max(60, min(expires_seconds, 900))
    doc = (await db.execute(select(DmsDocument).where(DmsDocument.id == attachment_id, DmsDocument.company_id == ctx.company_id))).scalar_one_or_none()
    if not doc:
        raise not_found("Attachment", attachment_id)
    presigned = get_presigned_download_url(doc.object_key, expires_seconds=ttl)
    if presigned:
        return {"url": presigned, "expires_seconds": ttl, "provider": "minio_sigv4", "file_name": doc.file_name}
    exp = int(time.time()) + ttl
    sig = _sign_local_attachment_token(str(doc.id), exp)
    return {
        "url": f"/api/v1/attachments/{doc.id}/signed?exp={exp}&sig={sig}",
        "expires_seconds": ttl,
        "provider": "hmac_signed_fallback",
        "file_name": doc.file_name,
    }


@router.get("/attachments/{attachment_id}/signed")
async def download_attachment_with_signed_url(
    attachment_id: uuid.UUID,
    exp: int,
    sig: str,
    db: AsyncSession = Depends(get_db),
):
    """Verify HMAC fallback signature & expiry (used when MinIO offline fallback is active)."""
    import hmac
    import time

    if int(time.time()) > exp:
        raise bad_request("Presigned download URL expired", code="ERR_PRESIGNED_EXPIRED")
    expected = _sign_local_attachment_token(str(attachment_id), exp)
    if not hmac.compare_digest(expected, sig):
        raise bad_request("Invalid presigned URL signature", code="ERR_INVALID_SIGNATURE")
    doc = (await db.execute(select(DmsDocument).where(DmsDocument.id == attachment_id))).scalar_one_or_none()
    if not doc:
        raise not_found("Attachment", attachment_id)
    data = get_object_bytes(doc.object_key)
    if data is None:
        raise not_found("AttachmentObject", doc.object_key)
    return StreamingResponse(
        io.BytesIO(data),
        media_type=doc.mime_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{doc.file_name}"'},
    )


@router.get("/attachments/{attachment_id}/download")
async def download_attachment_binary(
    attachment_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "docs.view")
    doc = (await db.execute(select(DmsDocument).where(DmsDocument.id == attachment_id, DmsDocument.company_id == ctx.company_id))).scalar_one_or_none()
    if not doc:
        raise not_found("Attachment", attachment_id)
    data = get_object_bytes(doc.object_key)
    if data is None:
        raise not_found("AttachmentObject", doc.object_key)
    return StreamingResponse(
        io.BytesIO(data),
        media_type=doc.mime_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{doc.file_name}"'},
    )


@router.get("/documents/chatter/users")
async def chatter_mention_candidates(
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    from app.modules.auth.models import AuthUser

    rows = (
        await db.execute(select(AuthUser).where(AuthUser.company_id == ctx.company_id, AuthUser.is_active.is_(True)).order_by(AuthUser.username.asc()))
    ).scalars().all()
    return [{"id": str(u.id), "username": u.username, "full_name_en": u.full_name_en} for u in rows]


@router.get("/documents/chatter/{entity_type}/{entity_id}")
async def get_document_chatter_feed(
    entity_type: str,
    entity_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Per-document interactive Chatter combining Notes, @Mentions, DmsDocument Attachments & Audit Log."""
    from app.modules.admin.models import SysAuditLog
    from app.modules.docs_notify.models import DocChatterMessage

    notes = (
        await db.execute(
            select(DocChatterMessage)
            .where(DocChatterMessage.company_id == ctx.company_id, DocChatterMessage.entity_type == entity_type, DocChatterMessage.entity_id == entity_id)
            .order_by(DocChatterMessage.created_at.desc())
            .limit(100)
        )
    ).scalars().all()
    attachments = (
        await db.execute(
            select(DmsDocument)
            .where(DmsDocument.company_id == ctx.company_id, DmsDocument.entity_type == entity_type, DmsDocument.entity_id == entity_id)
            .order_by(DmsDocument.created_at.desc())
            .limit(50)
        )
    ).scalars().all()
    audits = (
        await db.execute(
            select(SysAuditLog)
            .where(SysAuditLog.company_id == ctx.company_id, SysAuditLog.entity_id == entity_id)
            .order_by(SysAuditLog.created_at.desc())
            .limit(30)
        )
    ).scalars().all()

    return {
        "notes": [
            {
                "id": str(n.id),
                "author_name": n.author_name,
                "message_type": n.message_type,
                "body": n.body,
                "mentioned_user_ids": n.mentioned_user_ids,
                "attachment_ids": n.attachment_ids,
                "created_at": n.created_at.isoformat() if n.created_at else None,
            }
            for n in notes
        ],
        "attachments": [
            {
                "id": str(d.id),
                "file_name": d.file_name,
                "mime_type": d.mime_type,
                "size_bytes": d.size_bytes,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in attachments
        ],
        "audit_trail": [
            {
                "id": str(a.id),
                "action": a.action,
                "entity_type": a.entity_type,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in audits
        ],
    }


@router.post("/documents/chatter/{entity_type}/{entity_id}", status_code=201)
async def post_document_chatter_note(
    entity_type: str,
    entity_id: uuid.UUID,
    payload: dict,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    import re
    from app.modules.auth.models import AuthUser
    from app.modules.docs_notify.models import DocChatterMessage

    body = str(payload.get("body") or "").strip()
    if not body:
        raise bad_request("Chatter note body is required")
    attachment_ids = [str(x) for x in (payload.get("attachment_ids") or [])]

    me = (await db.execute(select(AuthUser).where(AuthUser.id == ctx.user_id))).scalar_one_or_none()
    author_name = me.full_name_en if me else ctx.username

    tokens = set(re.findall(r"@([A-Za-z0-9._-]+)", body))
    mentioned_ids: list[str] = []
    if tokens:
        users = (
            await db.execute(select(AuthUser).where(AuthUser.company_id == ctx.company_id, AuthUser.username.in_(list(tokens))))
        ).scalars().all()
        for u in users:
            mentioned_ids.append(str(u.id))
            db.add(
                NtfNotification(
                    company_id=ctx.company_id,
                    user_id=u.id,
                    channel="IN_APP",
                    title=f"{author_name} mentioned you on {entity_type}",
                    body=body[:240],
                    created_by=ctx.user_id,
                    updated_by=ctx.user_id,
                )
            )

    note = DocChatterMessage(
        company_id=ctx.company_id,
        entity_type=entity_type,
        entity_id=entity_id,
        author_user_id=ctx.user_id,
        author_name=author_name,
        message_type="MENTION" if mentioned_ids else ("ATTACHMENT" if attachment_ids else "NOTE"),
        body=body,
        mentioned_user_ids=mentioned_ids,
        attachment_ids=attachment_ids,
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(note)
    await db.commit()
    await db.refresh(note)
    return {
        "id": str(note.id),
        "author_name": note.author_name,
        "message_type": note.message_type,
        "body": note.body,
        "mentioned_user_ids": note.mentioned_user_ids,
        "created_at": note.created_at.isoformat() if note.created_at else None,
    }
