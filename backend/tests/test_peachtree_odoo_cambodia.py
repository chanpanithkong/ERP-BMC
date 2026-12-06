"""Integration & functional tests for LIFO valuation, Peachtree .ptb/CSV import, Cambodia GDT tax forms, Chatter, & Open Banking."""

import asyncio
import io
import uuid
import zipfile
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.modules.inventory.engine import issue_stock, receive_stock
from app.modules.inventory.models import WmsWarehouse
from app.modules.mdm.models import MdmProduct
from tests.conftest import login_as


@pytest.mark.asyncio
async def test_lifo_costing_engine_and_valuation(client: AsyncClient, db_session):
    admin = await login_as(client, "admin", "Admin@2026!")
    h = {"Authorization": f"Bearer {admin['access_token']}"}

    wh = (await db_session.execute(select(WmsWarehouse).limit(1))).scalar_one()

    # Create a LIFO product via API
    prod_res = await client.post(
        "/api/v1/mdm/products",
        headers=h,
        json={"sku": "LIFO-TEST-01", "name_en": "LIFO Test Item", "costing_method": "LIFO", "sales_price": "50.00"},
    )
    assert prod_res.status_code == 201, prod_res.text
    prod_id = uuid.UUID(prod_res.json()["id"])
    prod = (await db_session.execute(select(MdmProduct).where(MdmProduct.id == prod_id))).scalar_one()

    # Receive Batch 1 (5 units @ $10), then Batch 2 (5 units @ $20)
    await asyncio.sleep(0.02)
    await receive_stock(
        db_session,
        company_id=wh.company_id,
        branch_id=None,
        warehouse_id=wh.id,
        product_id=prod.id,
        actor_id=uuid.UUID(admin["user"]["id"]),
        qty=Decimal("5"),
        unit_cost_base=Decimal("10.00"),
        txn_type="ADJ_IN",
        doc_type="ADJ",
        doc_id=uuid.uuid4(),
        doc_no="LIFO-B1",
    )
    await asyncio.sleep(0.02)
    await receive_stock(
        db_session,
        company_id=wh.company_id,
        branch_id=None,
        warehouse_id=wh.id,
        product_id=prod.id,
        actor_id=uuid.UUID(admin["user"]["id"]),
        qty=Decimal("5"),
        unit_cost_base=Decimal("20.00"),
        txn_type="ADJ_IN",
        doc_type="ADJ",
        doc_id=uuid.uuid4(),
        doc_no="LIFO-B2",
    )

    # Issue 5 units under LIFO -> consumes Batch 2 ($20 * 5 = $100 COGS), leaving Batch 1 ($10 * 5 = $50)
    cogs = await issue_stock(
        db_session,
        company_id=wh.company_id,
        branch_id=None,
        warehouse_id=wh.id,
        product_id=prod.id,
        actor_id=uuid.UUID(admin["user"]["id"]),
        qty=Decimal("5"),
        txn_type="ADJ_OUT",
        doc_type="ADJ",
        doc_id=uuid.uuid4(),
        doc_no="LIFO-OUT1",
    )
    await db_session.commit()
    assert cogs == Decimal("100.0000")

    val_res = await client.get("/api/v1/inventory/valuation", headers=h)
    assert val_res.status_code == 200
    hit = next((it for it in val_res.json()["items"] if it["sku"] == "LIFO-TEST-01"), None)
    assert hit is not None
    assert hit["costing_method"] == "LIFO"
    assert Decimal(hit["total_value_base"]) == Decimal("50.0000")


@pytest.mark.asyncio
async def test_peachtree_ptb_unpack_and_csv_import(client: AsyncClient):
    admin = await login_as(client, "admin", "Admin@2026!")
    h = {"Authorization": f"Bearer {admin['access_token']}"}

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("COMPANY.DAT", b"\x00\x01BTRIEVE_BINARY_STUB")
        zf.writestr("Item.csv", "Item ID,Item Description,Sales Price 1,Costing Method\nPT-990,Peachtree UPS,120.00,LIFO\n")
    buf.seek(0)

    res = await client.post(
        "/api/v1/admin/imports/peachtree/inspect-ptb",
        headers=h,
        files={"file": ("acme_backup.ptb", buf.read(), "application/octet-stream")},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["btrieve_dat_count"] == 1
    assert len(body["imported_jobs"]) == 1
    assert body["imported_jobs"][0]["success_rows"] == 1


@pytest.mark.asyncio
async def test_cambodia_gdt_tax_forms_chatter_and_open_banking(client: AsyncClient):
    acct_sess = await login_as(client, "accountant", "Acct@2026!")
    h = {"Authorization": f"Bearer {acct_sess['access_token']}"}

    # 1. Compute Cambodia GDT P101 VAT + PDF
    tax_res = await client.post(
        "/api/v1/accounting/tax-forms/compute",
        headers=h,
        json={"form_code": "P101_VAT", "tax_year": 2026, "tax_month": 12, "fx_rate_khr": 4050},
    )
    assert tax_res.status_code == 201, tax_res.text
    filing_id = tax_res.json()["id"]
    pdf_res = await client.get(f"/api/v1/accounting/tax-forms/{filing_id}/pdf", headers=h)
    assert pdf_res.status_code == 200

    # 2. Chatter note with @admin mention
    post_ch = await client.post(
        f"/api/v1/documents/chatter/accounting_tax/{filing_id}",
        headers=h,
        json={"body": "Please verify P101 boxes @admin"},
    )
    assert post_ch.status_code == 201
    feed_ch = await client.get(f"/api/v1/documents/chatter/accounting_tax/{filing_id}", headers=h)
    assert feed_ch.status_code == 200
    assert len(feed_ch.json()["notes"]) >= 1

    # 3. Open-Banking connection & Sandbox Live Sync + Auto-Match
    accts = (await client.get("/api/v1/cash/accounts", headers=h)).json()
    conn_res = await client.post(
        "/api/v1/cash/open-banking/connections",
        headers=h,
        json={"bank_account_id": accts[0]["id"], "provider": "ABA_OPEN_API", "sync_mode": "SANDBOX"},
    )
    assert conn_res.status_code == 201, conn_res.text
    sync_res = await client.post(f"/api/v1/cash/open-banking/connections/{conn_res.json()['id']}/sync", headers=h)
    assert sync_res.status_code == 200, sync_res.text
    assert sync_res.json()["imported_lines"] >= 2
