import pytest
from httpx import AsyncClient

from tests.conftest import login_as


@pytest.mark.asyncio
async def test_phase7_workflow_rules_csv_import_integrations_and_wms_putaway_qc(client: AsyncClient):
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    h = {"Authorization": f"Bearer {admin_auth['access_token']}"}

    # 1. Approval Matrix Rule creation + listing
    rule = await client.post(
        "/api/v1/workflow/rules",
        headers=h,
        json={
            "document_type": "PURCHASE_ORDER",
            "step_order": 2,
            "min_amount_base": "2500.0000",
            "approver_role_code": "GENERAL_MANAGER",
        },
    )
    assert rule.status_code == 201, rule.text
    rules = (await client.get("/api/v1/workflow/rules", headers=h)).json()
    assert any(r["document_type"] == "PURCHASE_ORDER" and r["approver_role_code"] == "GENERAL_MANAGER" for r in rules)

    # 2. Admin Integration Endpoint registration + listing
    ep = await client.post(
        "/api/v1/admin/integrations",
        headers=h,
        json={"name": "Bakong Webhook", "provider": "BAKONG", "endpoint_url": "https://hooks.ictbmc.com/bakong"},
    )
    assert ep.status_code == 201, ep.text
    eps = (await client.get("/api/v1/admin/integrations", headers=h)).json()
    assert any(e["name"] == "Bakong Webhook" for e in eps)

    # 3. MDM CSV Product Dry-Run & Live Import (FR-043)
    csv_bytes = b"sku,name_en,name_km,sales_price,standard_cost,costing_method\nCSV-P7-01,USB-C Hub,USB Hub,35.0000,18.0000,WAC\n"
    dry = await client.post(
        "/api/v1/mdm/import/products?dry_run=true",
        headers=h,
        files={"file": ("products.csv", csv_bytes, "text/csv")},
    )
    assert dry.status_code == 200 and dry.json()["valid_rows"] == 1 and dry.json()["imported"] == 0, dry.text

    live = await client.post(
        "/api/v1/mdm/import/products?dry_run=false",
        headers=h,
        files={"file": ("products.csv", csv_bytes, "text/csv")},
    )
    assert live.status_code == 200 and live.json()["imported"] == 1, live.text

    # 4. WMS Putaway Task (Create -> Complete) & QC Inspection
    wh = (await client.get("/api/v1/warehouse/warehouses", headers=h)).json()[0]
    prod = (await client.get("/api/v1/mdm/products", headers=h)).json()["items"][0]

    put = await client.post(
        "/api/v1/warehouse/putaway",
        headers=h,
        json={"warehouse_id": wh["id"], "product_id": prod["id"], "qty": "15"},
    )
    assert put.status_code == 201, put.text
    put_id = put.json()["id"]

    put_done = await client.post(f"/api/v1/warehouse/putaway/{put_id}/complete", headers=h)
    assert put_done.status_code == 200 and put_done.json()["status"] == "COMPLETED", put_done.text

    qc = await client.post(
        "/api/v1/warehouse/inspections",
        headers=h,
        json={
            "source_type": "GRN",
            "source_id": wh["id"],
            "product_id": prod["id"],
            "qty_inspected": "15",
            "qty_passed": "14",
            "qty_failed": "1",
        },
    )
    assert qc.status_code == 201 and qc.json()["status"] == "PARTIAL_FAIL", qc.text
    qcs = (await client.get("/api/v1/warehouse/inspections", headers=h)).json()
    assert any(q["id"] == qc.json()["id"] for q in qcs)
