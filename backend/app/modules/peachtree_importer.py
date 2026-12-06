"""Peachtree / Sage 50 Native .ptb ZIP Inspector & CSV Migration Importer."""

import csv
import io
import uuid
import xml.etree.ElementTree as ET
import zipfile
from decimal import Decimal
from typing import Any

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.decimal_utils import ZERO_MONEY, round_money
from app.core.deps import get_current_user
from app.core.exceptions import bad_request
from app.core.rbac import CurrentUserContext, enforce_permission
from app.db.session import get_db
from app.modules.accounting.models import AccAccount
from app.modules.admin.models import SysImportError, SysImportJob
from app.modules.crm.models import CrmCustomer
from app.modules.mdm.models import MdmProduct, MdmUom
from app.modules.purchasing.models import PurSupplier

router = APIRouter(tags=["Peachtree / Sage 50 Migration & .ptb Restore"])

PEACHTREE_TEMPLATES: dict[str, dict[str, Any]] = {
    "chart_of_accounts": {
        "label_en": "Peachtree Chart of Accounts (Chart.csv)",
        "label_km": "ប្លង់គណនេយ្យ Peachtree",
        "headers": ["Account ID", "Account Description", "Account Type", "Inactive"],
        "sample": "Account ID,Account Description,Account Type,Inactive\n10150,ABA Operating USD,Cash,FALSE\n12050,Trade AR Legacy,Accounts Receivable,FALSE\n51050,Freight & Logistics Cost,Cost of Sales,FALSE\n",
    },
    "items": {
        "label_en": "Peachtree Inventory Items (Item.csv)",
        "label_km": "បញ្ជីទំនិញ Peachtree",
        "headers": ["Item ID", "Item Description", "Sales Price 1", "Costing Method", "Item Type", "UPC/SKU"],
        "sample": "Item ID,Item Description,Sales Price 1,Costing Method,Item Type,UPC/SKU\nPT-SRV-01,Dell PowerEdge Rack Server,2450.00,LIFO,Stock item,88500112233\nPT-CAB-06,Cat6 Shielded Patch Cable 5m,8.50,FIFO,Stock item,88500112244\n",
    },
    "customers": {
        "label_en": "Peachtree Customers (Customer.csv)",
        "label_km": "អតិថិជន Peachtree",
        "headers": ["Customer ID", "Customer Name", "Telephone 1", "Email", "Credit Limit", "Bill To Address 1"],
        "sample": "Customer ID,Customer Name,Telephone 1,Email,Credit Limit,Bill To Address 1\nPT-CUST-01,Bayon Retail Co. Ltd,+85523888999,ap@bayonretail.kh,15000.00,St 271 Phnom Penh\n",
    },
    "vendors": {
        "label_en": "Peachtree Vendors (Vendor.csv)",
        "label_km": "អ្នកផ្គត់ផ្គង់ Peachtree",
        "headers": ["Vendor ID", "Vendor Name", "Telephone 1", "Email", "Tax ID Number", "Address-Line One"],
        "sample": "Vendor ID,Vendor Name,Telephone 1,Email,Tax ID Number,Address-Line One\nPT-VEND-01,Mekong Pacific Wholesale,+85512777888,billing@mekongpac.kh,K001-88990011,Monivong Blvd Phnom Penh\n",
    },
}

_PT_ACCOUNT_TYPE_MAP = {
    "CASH": ("ASSET", "DEBIT"),
    "ACCOUNTS RECEIVABLE": ("ASSET", "DEBIT"),
    "INVENTORY": ("ASSET", "DEBIT"),
    "OTHER CURRENT ASSETS": ("ASSET", "DEBIT"),
    "FIXED ASSETS": ("ASSET", "DEBIT"),
    "ACCUMULATED DEPRECIATION": ("ASSET", "CREDIT"),
    "OTHER ASSETS": ("ASSET", "DEBIT"),
    "ACCOUNTS PAYABLE": ("LIABILITY", "CREDIT"),
    "OTHER CURRENT LIABILITIES": ("LIABILITY", "CREDIT"),
    "LONG TERM LIABILITIES": ("LIABILITY", "CREDIT"),
    "EQUITY-DOESN'T CLOSE": ("EQUITY", "CREDIT"),
    "EQUITY-RETAINED EARNINGS": ("EQUITY", "CREDIT"),
    "EQUITY-GETS CLOSED": ("EQUITY", "CREDIT"),
    "INCOME": ("REVENUE", "CREDIT"),
    "COST OF SALES": ("COGS", "DEBIT"),
    "EXPENSES": ("EXPENSE", "DEBIT"),
}

_MAX_PTB_ARCHIVE_BYTES = 50 * 1024 * 1024


def _normalize_row_keys(row: dict[str, Any]) -> dict[str, str]:
    return {(k or "").strip().lower(): (str(v) if v is not None else "").strip() for k, v in row.items()}


def _pick(r: dict[str, str], *aliases: str, default: str = "") -> str:
    for a in aliases:
        val = r.get(a.lower())
        if val:
            return val
    return default


def _map_costing(raw: str) -> str:
    u = (raw or "WAC").strip().upper()
    if "LIFO" in u:
        return "LIFO"
    if "FIFO" in u:
        return "FIFO"
    if "SPEC" in u:
        return "SPECIFIC_ID"
    return "WAC"


async def _ingest_rows(
    db: AsyncSession,
    *,
    ctx: CurrentUserContext,
    entity_type: str,
    file_name: str,
    rows: list[dict[str, Any]],
) -> dict[str, Any]:
    job = SysImportJob(
        company_id=ctx.company_id,
        entity_type=f"PEACHTREE_{entity_type.upper()}",
        file_name=file_name,
        status="COMPLETED",
        total_rows=len(rows),
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(job)
    await db.flush()

    default_uom = (await db.execute(select(MdmUom).where(MdmUom.company_id == ctx.company_id).limit(1))).scalar_one_or_none()
    ok_cnt = 0
    err_cnt = 0
    errors_preview: list[dict] = []

    for idx, raw_row in enumerate(rows, start=1):
        r = _normalize_row_keys(raw_row)
        try:
            if entity_type == "chart_of_accounts":
                code = _pick(r, "account id", "code", "account_id")
                name_en = _pick(r, "account description", "name_en", "description", default=code)
                pt_type = _pick(r, "account type", "account_type", default="Expenses").upper()
                acc_type, normal_bal = _PT_ACCOUNT_TYPE_MAP.get(pt_type, ("EXPENSE", "DEBIT"))
                if not code:
                    raise ValueError("Missing Account ID")
                existing = (
                    await db.execute(select(AccAccount).where(AccAccount.company_id == ctx.company_id, AccAccount.code == code))
                ).scalar_one_or_none()
                if existing:
                    existing.name_en = name_en
                    existing.account_type = acc_type
                else:
                    db.add(
                        AccAccount(
                            company_id=ctx.company_id,
                            code=code[:20],
                            name_en=name_en[:160],
                            account_type=acc_type,
                            normal_balance=normal_bal,
                            created_by=ctx.user_id,
                            updated_by=ctx.user_id,
                        )
                    )
            elif entity_type == "items":
                sku = _pick(r, "item id", "sku", "item_id")
                name_en = _pick(r, "item description", "description", "name_en", default=sku)
                price = round_money(Decimal(_pick(r, "sales price 1", "sales_price", "price", default="0") or "0"))
                costing = _map_costing(_pick(r, "costing method", "costing_method", default="WAC"))
                barcode = _pick(r, "upc/sku", "barcode") or None
                if not sku:
                    raise ValueError("Missing Item ID / SKU")
                existing = (
                    await db.execute(select(MdmProduct).where(MdmProduct.company_id == ctx.company_id, MdmProduct.sku == sku))
                ).scalar_one_or_none()
                if existing:
                    existing.name_en = name_en[:180]
                    existing.sales_price = price
                    existing.costing_method = costing
                else:
                    db.add(
                        MdmProduct(
                            company_id=ctx.company_id,
                            sku=sku[:64],
                            barcode=barcode[:64] if barcode else None,
                            name_en=name_en[:180],
                            base_uom_id=default_uom.id if default_uom else None,
                            costing_method=costing,
                            sales_price=price,
                            created_by=ctx.user_id,
                            updated_by=ctx.user_id,
                        )
                    )
            elif entity_type == "customers":
                cust_code = _pick(r, "customer id", "customer_code", "code")
                name_en = _pick(r, "customer name", "name_en", "name", default=cust_code)
                if not cust_code:
                    raise ValueError("Missing Customer ID")
                existing = (
                    await db.execute(select(CrmCustomer).where(CrmCustomer.company_id == ctx.company_id, CrmCustomer.customer_code == cust_code))
                ).scalar_one_or_none()
                credit_lim = round_money(Decimal(_pick(r, "credit limit", "credit_limit_base", default="0") or "0"))
                if not existing:
                    db.add(
                        CrmCustomer(
                            company_id=ctx.company_id,
                            customer_code=cust_code[:30],
                            name_en=name_en[:160],
                            phone=_pick(r, "telephone 1", "phone")[:30] or None,
                            email=_pick(r, "email")[:150] or None,
                            address=_pick(r, "bill to address 1", "address") or None,
                            credit_limit_base=max(ZERO_MONEY, credit_lim),
                            created_by=ctx.user_id,
                            updated_by=ctx.user_id,
                        )
                    )
            elif entity_type == "vendors":
                supp_code = _pick(r, "vendor id", "supplier_code", "code")
                name_en = _pick(r, "vendor name", "name_en", "name", default=supp_code)
                if not supp_code:
                    raise ValueError("Missing Vendor ID")
                existing = (
                    await db.execute(select(PurSupplier).where(PurSupplier.company_id == ctx.company_id, PurSupplier.supplier_code == supp_code))
                ).scalar_one_or_none()
                if not existing:
                    db.add(
                        PurSupplier(
                            company_id=ctx.company_id,
                            supplier_code=supp_code[:30],
                            name_en=name_en[:160],
                            phone=_pick(r, "telephone 1", "phone")[:30] or None,
                            email=_pick(r, "email")[:150] or None,
                            vat_tin=_pick(r, "tax id number", "vat_tin")[:40] or None,
                            address=_pick(r, "address-line one", "address") or None,
                            created_by=ctx.user_id,
                            updated_by=ctx.user_id,
                        )
                    )
            else:
                raise ValueError(f"Unsupported entity_type '{entity_type}'")
            ok_cnt += 1
        except Exception as exc:
            err_cnt += 1
            err_obj = SysImportError(
                company_id=ctx.company_id,
                import_job_id=job.id,
                row_number=idx,
                error_code="PEACHTREE_ROW_ERROR",
                error_message=str(exc),
                raw_row=raw_row,
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
            db.add(err_obj)
            if len(errors_preview) < 10:
                errors_preview.append({"row": idx, "error": str(exc)})

    job.success_rows = ok_cnt
    job.error_rows = err_cnt
    await db.commit()
    return {
        "job_id": str(job.id),
        "entity_type": job.entity_type,
        "file_name": job.file_name,
        "total_rows": job.total_rows,
        "success_rows": ok_cnt,
        "error_rows": err_cnt,
        "errors": errors_preview,
    }


@router.get("/admin/imports/peachtree/templates")
async def list_peachtree_templates(ctx: CurrentUserContext = Depends(get_current_user)):
    enforce_permission(ctx, "system.view")
    return [
        {"entity_type": k, "label_en": v["label_en"], "label_km": v["label_km"], "headers": v["headers"]}
        for k, v in PEACHTREE_TEMPLATES.items()
    ]


@router.get("/admin/imports/peachtree/sample/{entity_type}")
async def download_peachtree_sample_csv(entity_type: str, ctx: CurrentUserContext = Depends(get_current_user)):
    enforce_permission(ctx, "system.view")
    meta = PEACHTREE_TEMPLATES.get(entity_type)
    if not meta:
        raise bad_request(f"Unknown Peachtree template: {entity_type}")
    return PlainTextResponse(
        meta["sample"],
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="peachtree_{entity_type}_sample.csv"'},
    )


@router.post("/admin/imports/peachtree/csv", status_code=201)
async def import_peachtree_csv(
    entity_type: str = Form(...),
    file: UploadFile = File(...),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "system.manage")
    raw = await file.read()
    text_data = raw.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text_data))
    rows = [dict(r) for r in reader if any(v for v in r.values())]
    return await _ingest_rows(db, ctx=ctx, entity_type=entity_type, file_name=file.filename or f"peachtree_{entity_type}.csv", rows=rows)


def _infer_entity_from_filename(name: str) -> str:
    low = name.lower()
    if "chart" in low or "account" in low or "coa" in low:
        return "chart_of_accounts"
    if "cust" in low:
        return "customers"
    if "vend" in low or "supp" in low:
        return "vendors"
    return "items"


@router.post("/admin/imports/peachtree/inspect-ptb", status_code=201)
async def inspect_and_restore_ptb(
    file: UploadFile = File(...),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Unpack a Peachtree (.ptb/.zip) backup, catalog proprietary Btrieve .DAT files, and auto-import any embedded CSV/XML tables."""
    enforce_permission(ctx, "system.manage")
    raw = await file.read()
    if len(raw) > _MAX_PTB_ARCHIVE_BYTES:
        raise bad_request("Backup archive exceeds 50 MB upload limit")
    if not zipfile.is_zipfile(io.BytesIO(raw)):
        raise bad_request("File is not a valid Peachtree .ptb (ZIP) archive")

    btrieve_tables: list[dict] = []
    imported_jobs: list[dict] = []
    metadata_files: list[str] = []

    with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
        infos = zf.infolist()
        total_uncompressed = sum(i.file_size for i in infos)
        if total_uncompressed > _MAX_PTB_ARCHIVE_BYTES * 4:
            raise bad_request("Expanded archive exceeds safety limit")

        for info in infos:
            if info.is_dir():
                continue
            fname = info.filename
            low = fname.lower()
            if low.endswith(".dat") or low.endswith(".ddf"):
                btrieve_tables.append({"file": fname, "size_bytes": info.file_size, "format": "Pervasive Btrieve Binary"})
            elif low.endswith(".csv"):
                data = zf.read(info).decode("utf-8-sig", errors="replace")
                rows = [dict(r) for r in csv.DictReader(io.StringIO(data)) if any(v for v in r.values())]
                if rows:
                    inferred = _infer_entity_from_filename(fname)
                    imported_jobs.append(
                        await _ingest_rows(db, ctx=ctx, entity_type=inferred, file_name=f"{file.filename}:{fname}", rows=rows)
                    )
            elif low.endswith(".xml"):
                metadata_files.append(fname)
                try:
                    root = ET.fromstring(zf.read(info))
                    rows = [{child.tag: (child.text or "").strip() for child in elem} for elem in root]
                    if rows and isinstance(rows[0], dict) and len(rows[0]) > 0:
                        inferred = _infer_entity_from_filename(fname)
                        imported_jobs.append(
                            await _ingest_rows(db, ctx=ctx, entity_type=inferred, file_name=f"{file.filename}:{fname}", rows=rows)
                        )
                except ET.ParseError:
                    pass
            else:
                metadata_files.append(fname)

    if not imported_jobs:
        audit_job = SysImportJob(
            company_id=ctx.company_id,
            entity_type="PEACHTREE_PTB_ARCHIVE",
            file_name=file.filename or "backup.ptb",
            status="INSPECTED_BTRIEVE" if btrieve_tables else "COMPLETED",
            total_rows=len(btrieve_tables),
            success_rows=0,
            error_rows=0,
            created_by=ctx.user_id,
            updated_by=ctx.user_id,
        )
        db.add(audit_job)
        await db.commit()

    return {
        "archive_name": file.filename,
        "btrieve_dat_count": len(btrieve_tables),
        "btrieve_tables": btrieve_tables[:50],
        "metadata_files": metadata_files[:30],
        "imported_jobs": imported_jobs,
        "btrieve_note": (
            "Proprietary Pervasive Btrieve (.DAT) tables were cataloged. Export Chart/Customer/Vendor/Item CSVs in Sage 50 (File -> Select Import/Export) and upload them below to load rows directly."
            if btrieve_tables and not imported_jobs
            else "Embedded CSV/XML backup datasets imported successfully."
        ),
    }
