import pytest
from httpx import AsyncClient

from tests.conftest import login_as


@pytest.mark.asyncio
async def test_record_scope_own_and_optimistic_patch_across_master_entities(client: AsyncClient):
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    h = {"Authorization": f"Bearer {admin_auth['access_token']}"}

    # Create a SALES_OFFICER (record_scope == 'own')
    so_user = await client.post(
        "/api/v1/auth/users",
        headers=h,
        json={
            "username": "sales_rep1",
            "email": "rep1@ictbmc.com",
            "full_name_en": "Rep One",
            "password": "RepStrong@2026!",
            "role_codes": ["SALES_OFFICER"],
        },
    )
    assert so_user.status_code == 201
    rep_auth = await login_as(client, "sales_rep1", "RepStrong@2026!")
    rep_h = {"Authorization": f"Bearer {rep_auth['access_token']}"}

    cust = (await client.get("/api/v1/crm/customers", headers=h)).json()["items"][0]
    wh = (await client.get("/api/v1/warehouse/warehouses", headers=h)).json()[0]
    prod = (await client.get("/api/v1/mdm/products", headers=h)).json()["items"][0]

    # Admin creates an SO; Rep creates an SO -> Rep should see ONLY own SO
    admin_so = await client.post(
        "/api/v1/sales/orders",
        headers=h,
        json={"customer_id": cust["id"], "warehouse_id": wh["id"], "order_date": "2026-12-02", "lines": [{"product_id": prod["id"], "qty": "1", "unit_price_txn": "100.0000"}]},
    )
    rep_so = await client.post(
        "/api/v1/sales/orders",
        headers=rep_h,
        json={"customer_id": cust["id"], "warehouse_id": wh["id"], "order_date": "2026-12-02", "lines": [{"product_id": prod["id"], "qty": "1", "unit_price_txn": "100.0000"}]},
    )
    assert admin_so.status_code == 201 and rep_so.status_code == 201

    rep_orders = (await client.get("/api/v1/sales/orders", headers=rep_h)).json()
    assert len(rep_orders) == 1 and rep_orders[0]["id"] == rep_so.json()["id"]

    admin_orders = (await client.get("/api/v1/sales/orders", headers=h)).json()
    assert len(admin_orders) >= 2

    # Optimistic PATCH (409 STALE_VERSION + 422 UNKNOWN_FIELD) on Customer, Product, Supplier, Employee
    sup = (await client.get("/api/v1/purchasing/suppliers", headers=h)).json()[0]
    emp = (await client.get("/api/v1/hr/employees", headers=h)).json()[0]

    assert (await client.patch(f"/api/v1/crm/customers/{cust['id']}", headers=h, json={"phone": "+85512000111", "bad_col": 1})).json()["error"]["code"] == "UNKNOWN_FIELD"

    p1 = await client.patch(f"/api/v1/crm/customers/{cust['id']}", headers=h, json={"phone": "+85512000111", "row_version": 1})
    assert p1.status_code == 200 and p1.json()["row_version"] == 2
    p_stale = await client.patch(f"/api/v1/crm/customers/{cust['id']}", headers=h, json={"phone": "+85512999999", "row_version": 1})
    assert p_stale.status_code == 409 and p_stale.json()["error"]["code"] == "STALE_VERSION"

    assert (await client.patch(f"/api/v1/mdm/products/{prod['id']}", headers=h, json={"sales_price": "999.0000", "row_version": 1})).status_code == 200
    assert (await client.patch(f"/api/v1/purchasing/suppliers/{sup['id']}", headers=h, json={"payment_terms": "NET_45", "row_version": 1})).status_code == 200

    # HR_MANAGER updates Employee with row_version (admin without HR_MANAGER gets 403)
    assert (await client.patch(f"/api/v1/hr/employees/{emp['id']}", headers=h, json={"tax_dependents": 2, "row_version": 1})).status_code == 403
    hr_user = await client.post(
        "/api/v1/auth/users",
        headers=h,
        json={"username": "hr_mgr1", "email": "hr1@ictbmc.com", "full_name_en": "HR Manager", "password": "HrStrong@2026!", "role_codes": ["HR_MANAGER"]},
    )
    assert hr_user.status_code == 201
    hr_auth = await login_as(client, "hr_mgr1", "HrStrong@2026!")
    hr_h = {"Authorization": f"Bearer {hr_auth['access_token']}"}
    assert (await client.patch(f"/api/v1/hr/employees/{emp['id']}", headers=hr_h, json={"tax_dependents": 2, "row_version": 1})).status_code == 200


@pytest.mark.asyncio
async def test_tax_ledger_three_way_override_pos_lists_and_workflows(client: AsyncClient):
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    fin_auth = await login_as(client, "finance", "Finance@2026!")
    h = {"Authorization": f"Bearer {admin_auth['access_token']}"}
    fin_h = {"Authorization": f"Bearer {fin_auth['access_token']}"}

    # Workflow rule & multi-step workflow definition
    r_wf = await client.post("/api/v1/workflow/workflows", headers=h, json={"document_type": "PURCHASE_ORDER", "name": "PO Standard", "steps": [{"step_order": 1, "min_amount_base": "500.0000", "approver_role_code": "FINANCE_MANAGER"}]})
    assert r_wf.status_code == 201 and r_wf.json()["steps_count"] == 1

    # Sales Invoice Post -> populates Tax Ledger VAT_OUTPUT
    cust = (await client.get("/api/v1/crm/customers", headers=h)).json()["items"][0]
    prod = (await client.get("/api/v1/mdm/products", headers=h)).json()["items"][0]
    inv = (await client.post("/api/v1/sales/invoices", headers=h, json={"customer_id": cust["id"], "invoice_date": "2026-12-02", "lines": [{"product_id": prod["id"], "qty": "2", "unit_price_txn": "500.0000", "tax_rate_pct": "10"}]})).json()
    assert (await client.post(f"/api/v1/sales/invoices/{inv['id']}/post", headers=fin_h)).status_code == 200

    # PO -> GRN -> Variance Bill -> Override Match -> Tax Ledger VAT_INPUT
    sup = (await client.get("/api/v1/purchasing/suppliers", headers=h)).json()[0]
    wh = (await client.get("/api/v1/warehouse/warehouses", headers=h)).json()[0]
    po = (await client.post("/api/v1/purchasing/orders", headers=h, json={"supplier_id": sup["id"], "warehouse_id": wh["id"], "order_date": "2026-12-02", "lines": [{"product_id": prod["id"], "qty": "5", "unit_cost_txn": "100.0000", "tax_rate_pct": "10"}]})).json()
    assert (await client.post(f"/api/v1/purchasing/orders/{po['id']}/approve", headers=fin_h)).status_code == 200
    po_det = (await client.get(f"/api/v1/purchasing/orders/{po['id']}", headers=h)).json()
    grn = (await client.post("/api/v1/purchasing/grn", headers=h, json={"purchase_order_id": po["id"], "receipt_date": "2026-12-02", "lines": [{"purchase_order_line_id": po_det["lines"][0]["id"], "qty_received": "5"}]})).json()
    assert (await client.post(f"/api/v1/purchasing/grn/{grn['id']}/post", headers=h)).status_code == 200

    # Bill with 15% higher price triggers VARIANCE_HOLD, then Finance overrides match
    bill = (await client.post("/api/v1/purchasing/bills", headers=h, json={"supplier_id": sup["id"], "purchase_order_id": po["id"], "grn_id": grn["id"], "bill_date": "2026-12-02", "lines": [{"product_id": prod["id"], "purchase_order_line_id": po_det["lines"][0]["id"], "qty": "5", "unit_cost_txn": "115.0000", "tax_rate_pct": "10"}]})).json()
    hold = await client.post(f"/api/v1/purchasing/bills/{bill['id']}/post", headers=fin_h)
    assert hold.status_code == 200 and hold.json()["status"] == "VARIANCE_HOLD"

    ovr = await client.post(f"/api/v1/purchasing/bills/{bill['id']}/override-match?reason=Freight", headers=fin_h)
    assert ovr.status_code == 200 and ovr.json()["match_status"] == "OVERRIDDEN"

    tax_entries = (await client.get("/api/v1/accounting/tax-ledger", headers=fin_h)).json()
    tax_types = {e["tax_type"] for e in tax_entries}
    assert "VAT_OUTPUT" in tax_types and "VAT_INPUT" in tax_types

    # POS Shift & Orders listing endpoints
    assert (await client.get("/api/v1/pos/shifts", headers=h)).status_code == 200
    assert (await client.get("/api/v1/pos/orders", headers=h)).status_code == 200
