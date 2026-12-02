from decimal import Decimal

import pytest
from httpx import AsyncClient

from tests.conftest import login_as


@pytest.mark.asyncio
async def test_crm_opportunity_to_quote_loyalty_and_sales_return_pr03(client: AsyncClient):
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    fin_auth = await login_as(client, "finance", "Finance@2026!")
    h = {"Authorization": f"Bearer {admin_auth['access_token']}"}
    fin_h = {"Authorization": f"Bearer {fin_auth['access_token']}"}

    cust = (await client.get("/api/v1/crm/customers", headers=h)).json()["items"][0]
    wh = (await client.get("/api/v1/warehouse/warehouses", headers=h)).json()[0]
    prod = (await client.get("/api/v1/mdm/products", headers=h)).json()["items"][0]

    # Cambodia party address & loyalty
    addr = await client.post(
        "/api/v1/crm/addresses",
        headers=h,
        json={"party_id": cust["id"], "phum": "Phum 1", "sangkat": "Tonle Bassac", "khan": "Chamkar Mon", "province": "Phnom Penh", "phone_e164": "+85512888999"},
    )
    assert addr.status_code == 201

    lp = (await client.post("/api/v1/crm/loyalty/programs", headers=h, json={"name": "VIP Gold"})).json()
    adj = await client.post("/api/v1/crm/loyalty/adjust", headers=h, json={"program_id": lp["id"], "customer_id": cust["id"], "points_delta": "250.0000"})
    assert adj.status_code == 201 and Decimal(adj.json()["new_balance"]) == Decimal("250.00")

    # Opportunity -> Convert to Quotation
    opp = (await client.post("/api/v1/crm/opportunities", headers=h, json={"title": "Annual Supply", "customer_id": cust["id"], "expected_revenue_base": "2000.0000"})).json()
    conv = await client.post(f"/api/v1/crm/opportunities/{opp['id']}/convert", headers=h)
    assert conv.status_code == 200 and conv.json()["doc_no"].startswith("QT-")

    # Sales Return -> Post (PR-03 restores stock + balanced GL)
    sr = (
        await client.post(
            "/api/v1/sales/returns",
            headers=h,
            json={"customer_id": cust["id"], "warehouse_id": wh["id"], "return_date": "2026-12-02", "reason": "Damaged box", "lines": [{"product_id": prod["id"], "qty_returned": "1", "unit_price_txn": "100.0000"}]},
        )
    ).json()
    sr_post = await client.post(f"/api/v1/sales/returns/{sr['id']}/post", headers=fin_h)
    assert sr_post.status_code == 200 and sr_post.json()["status"] == "POSTED"


@pytest.mark.asyncio
async def test_purchasing_rfq_award_landed_cost_and_wms_cycle_count(client: AsyncClient):
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    fin_auth = await login_as(client, "finance", "Finance@2026!")
    h = {"Authorization": f"Bearer {admin_auth['access_token']}"}
    fin_h = {"Authorization": f"Bearer {fin_auth['access_token']}"}

    sup = (await client.get("/api/v1/purchasing/suppliers", headers=h)).json()[0]
    wh = (await client.get("/api/v1/warehouse/warehouses", headers=h)).json()[0]
    prod = (await client.get("/api/v1/mdm/products", headers=h)).json()["items"][0]

    # RFQ -> Quote -> Award -> Draft PO
    rfq = (await client.post("/api/v1/purchasing/rfqs", headers=h, json={"issue_date": "2026-12-02", "lines": [{"product_id": prod["id"], "qty_requested": "10"}]})).json()
    resp = (await client.post(f"/api/v1/purchasing/rfqs/{rfq['id']}/responses", headers=h, json={"supplier_id": sup["id"], "quoted_total_base": "7000.0000", "lead_time_days": 5})).json()
    award = await client.post(f"/api/v1/purchasing/rfqs/{rfq['id']}/award", headers=h, json={"response_id": resp["id"], "warehouse_id": wh["id"]})
    assert award.status_code == 200 and award.json()["po_doc_no"].startswith("PO-")

    # Approve PO & Receive GRN -> Post Landed Cost Voucher (PR-17)
    po_id = award.json()["po_id"]
    assert (await client.post(f"/api/v1/purchasing/orders/{po_id}/approve", headers=fin_h)).status_code == 200
    po_detail = (await client.get(f"/api/v1/purchasing/orders/{po_id}", headers=h)).json()
    grn = (await client.post("/api/v1/purchasing/grn", headers=h, json={"purchase_order_id": po_id, "receipt_date": "2026-12-02", "lines": [{"purchase_order_line_id": po_detail["lines"][0]["id"], "qty_received": "10"}]})).json()
    assert (await client.post(f"/api/v1/purchasing/grn/{grn['id']}/post", headers=h)).status_code == 200

    lcv = (await client.post("/api/v1/purchasing/landed-costs", headers=h, json={"grn_id": grn["id"], "allocation_method": "BY_VALUE", "total_landed_cost_base": "200.0000"})).json()
    lcv_post = await client.post(f"/api/v1/purchasing/landed-costs/{lcv['id']}/post", headers=fin_h)
    assert lcv_post.status_code == 200 and lcv_post.json()["status"] == "POSTED"

    # WMS Inspection, Putaway, Cycle Count variance post (PR-14)
    qc = await client.post("/api/v1/warehouse/inspections", headers=h, json={"source_id": grn["id"], "product_id": prod["id"], "qty_inspected": "10", "qty_passed": "10"})
    assert qc.status_code == 201 and qc.json()["status"] == "PASSED"

    pw = (await client.post("/api/v1/warehouse/putaway", headers=h, json={"warehouse_id": wh["id"], "product_id": prod["id"], "qty": "10"})).json()
    assert (await client.post(f"/api/v1/warehouse/putaway/{pw['id']}/complete", headers=h)).json()["status"] == "COMPLETED"

    cnt = (await client.post("/api/v1/warehouse/counts", headers=h, json={"warehouse_id": wh["id"], "count_date": "2026-12-02", "lines": [{"product_id": prod["id"], "counted_qty": "9"}]})).json()
    cnt_post = await client.post(f"/api/v1/warehouse/counts/{cnt['id']}/post", headers=h)
    assert cnt_post.status_code == 200 and cnt_post.json()["status"] == "POSTED"


@pytest.mark.asyncio
async def test_cash_closing_fx_reval_asset_disposal_and_bulk_import(client: AsyncClient):
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    fin_auth = await login_as(client, "finance", "Finance@2026!")
    h = {"Authorization": f"Bearer {admin_auth['access_token']}"}
    fin_h = {"Authorization": f"Bearer {fin_auth['access_token']}"}

    banks = (await client.get("/api/v1/cash/accounts", headers=h)).json()
    # Cash Closing with short variance (PR-08) + Inter-Bank Transfer
    close = await client.post("/api/v1/cash/closings", headers=fin_h, json={"bank_account_id": banks[0]["id"], "closing_date": "2026-12-02", "expected_balance_base": "500.0000", "counted_balance_base": "495.0000"})
    assert close.status_code == 201 and Decimal(close.json()["variance_base"]) == Decimal("-5.0000")

    trf = await client.post("/api/v1/cash/transfers", headers=fin_h, json={"from_bank_account_id": banks[0]["id"], "to_bank_account_id": banks[1]["id"], "transfer_date": "2026-12-02", "amount_base": "50.0000"})
    assert trf.status_code == 201

    # FX Revaluation (PR-28)
    reval = await client.post("/api/v1/accounting/fx-revaluation", headers=fin_h, json={"reval_date": "2026-12-02", "currency": "KHR", "closing_rate": "0.00024500", "reference_gain_loss_base": "12.5000"})
    assert reval.status_code == 201 and reval.json()["journal_entry_id"] is not None

    # Asset Maintenance & Disposal (PR-26)
    asset = (await client.post("/api/v1/fixed-assets", headers=fin_h, json={"name_en": "Server Rack", "acquisition_date": "2026-01-01", "acquisition_cost_base": "1000.0000", "useful_life_months": 60})).json()
    maint = await client.post(f"/api/v1/assets/{asset['id']}/maintenance", headers=fin_h, json={"maintenance_date": "2026-12-02", "description": "PSU replacement", "cost_base": "40.0000"})
    assert maint.status_code == 201
    disp = await client.post(f"/api/v1/assets/{asset['id']}/dispose", headers=fin_h, json={"disposal_date": "2026-12-02", "proceeds_base": "850.0000"})
    assert disp.status_code == 200 and Decimal(disp.json()["gain_loss_base"]) == Decimal("-150.0000")

    # Trial Balance stays balanced across all automated postings
    tb = (await client.get("/api/v1/accounting/statements/trial-balance", headers=fin_h)).json()
    assert tb["balanced"] is True

    # Product Bulk Import Job (catches duplicate SKU)
    imp = await client.post("/api/v1/admin/imports/products", headers=h, json={"items": [{"sku": "LAP-001", "name_en": "Dup"}, {"sku": "CAB-999", "name_en": "USB-C Cable", "sales_price": "15.0000"}]})
    assert imp.status_code == 201 and imp.json()["success_rows"] == 1 and imp.json()["error_rows"] == 1
