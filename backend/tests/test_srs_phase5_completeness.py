from decimal import Decimal
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.accounting.models import AccAccount
from app.modules.hr.models import HrEmployee
from app.modules.mdm.models import MdmUom
from tests.conftest import login_as


@pytest.mark.asyncio
async def test_phase5_inventory_wms_mfg_projects_mdm_expenses_notifications_attachments(
    client: AsyncClient, db_session: AsyncSession
):
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    h = {"Authorization": f"Bearer {admin_auth['access_token']}"}

    wh = (await client.get("/api/v1/warehouse/warehouses", headers=h)).json()[0]
    cust = (await client.get("/api/v1/crm/customers", headers=h)).json()["items"][0]

    # 1. WMS Packages
    pkg = await client.post(
        "/api/v1/warehouse/packages",
        headers=h,
        json={"package_no": "PKG-P5-001", "weight_kg": "4.2500"},
    )
    assert pkg.status_code == 201, pkg.text
    pkgs = (await client.get("/api/v1/warehouse/packages", headers=h)).json()
    assert any(p["package_no"] == "PKG-P5-001" for p in pkgs)

    # 2. Inventory Lots, Valuation, Reorder Alerts, Reservations
    raw_prod = (
        await client.post(
            "/api/v1/mdm/products",
            headers=h,
            json={
                "sku": "RAW-P5-01",
                "name_en": "Raw Aluminum Sheet",
                "costing_method": "FIFO",
                "sales_price": "40.0000",
                "standard_cost": "20.0000",
                "reorder_point": "50.000000",
                "reorder_qty": "100.000000",
            },
        )
    ).json()
    fg_prod = (
        await client.post(
            "/api/v1/mdm/products",
            headers=h,
            json={
                "sku": "FG-P5-01",
                "name_en": "Finished Enclosure",
                "costing_method": "WAC",
                "sales_price": "150.0000",
                "standard_cost": "75.0000",
            },
        )
    ).json()

    adj = await client.post(
        "/api/v1/inventory/adjustments",
        headers=h,
        json={
            "warehouse_id": wh["id"],
            "product_id": raw_prod["id"],
            "qty_delta": "12",
            "unit_cost_base": "20.0000",
            "reason_code": "OPENING",
        },
    )
    assert adj.status_code == 201, adj.text

    lots = (await client.get("/api/v1/inventory/lots", headers=h)).json()
    assert any(l["sku"] == "RAW-P5-01" for l in lots)

    val = (await client.get("/api/v1/inventory/valuation", headers=h)).json()
    assert Decimal(val["total_valuation_base"]) >= Decimal("240.0000")

    reorder = (await client.get("/api/v1/inventory/reorder", headers=h)).json()
    assert any(r["sku"] == "RAW-P5-01" for r in reorder)

    resv = await client.get("/api/v1/inventory/reservations", headers=h)
    assert resv.status_code == 200

    # Create SRS-role users: ops_mgr (mfg, projects, accounting), approver_mgr (expenses.approve), exp_emp (expenses.create)
    for uname, roles in [
        ("ops_p5", ["PRODUCTION_MANAGER", "PROJECT_MANAGER", "ACCOUNTANT", "INVENTORY_MANAGER", "WAREHOUSE_STAFF"]),
        ("mgr_p5", ["GENERAL_MANAGER"]),
        ("emp_p5", ["EMPLOYEE"]),
    ]:
        u_resp = await client.post(
            "/api/v1/auth/users",
            headers=h,
            json={
                "username": uname,
                "email": f"{uname}@ictbmc.com",
                "full_name_en": f"User {uname}",
                "password": "StrongUser@2026!",
                "role_codes": roles,
            },
        )
        assert u_resp.status_code == 201, u_resp.text

    ops_h = {"Authorization": f"Bearer {(await login_as(client, 'ops_p5', 'StrongUser@2026!'))['access_token']}"}
    mgr_h = {"Authorization": f"Bearer {(await login_as(client, 'mgr_p5', 'StrongUser@2026!'))['access_token']}"}
    emp_h = {"Authorization": f"Bearer {(await login_as(client, 'emp_p5', 'StrongUser@2026!'))['access_token']}"}

    # 3. Manufacturing Start -> Complete
    bom_resp = await client.post(
        "/api/v1/mfg/boms",
        headers=ops_h,
        json={
            "bom_code": "BOM-P5-99",
            "product_id": fg_prod["id"],
            "output_qty": "1.000000",
            "lines": [{"component_product_id": raw_prod["id"], "qty_required": "2.000000"}],
        },
    )
    assert bom_resp.status_code == 201, bom_resp.text
    bom = bom_resp.json()
    wo_resp = await client.post(
        "/api/v1/mfg/work-orders",
        headers=ops_h,
        json={
            "bom_id": bom["id"],
            "warehouse_id": wh["id"],
            "planned_qty": "2.000000",
            "direct_labor_base": "10.0000",
            "overhead_base": "5.0000",
            "due_date": "2026-12-31",
        },
    )
    assert wo_resp.status_code == 201, wo_resp.text
    wo = wo_resp.json()
    wo_start = await client.post(f"/api/v1/mfg/work-orders/{wo['id']}/start", headers=ops_h)
    assert wo_start.status_code == 200 and wo_start.json()["status"] == "IN_PROGRESS", wo_start.text
    wo_done = await client.post(f"/api/v1/mfg/work-orders/{wo['id']}/complete", headers=ops_h)
    assert wo_done.status_code == 200, wo_done.text

    # 4. Project Timesheets & Billing to Sales Invoice
    emp = (await db_session.execute(select(HrEmployee).limit(1))).scalar_one()
    prj_resp = await client.post(
        "/api/v1/projects",
        headers=ops_h,
        json={
            "name_en": "ERP Rollout Phase 5",
            "customer_id": cust["id"],
            "budget_base": "5000.0000",
            "start_date": "2026-12-01",
        },
    )
    assert prj_resp.status_code == 201, prj_resp.text
    prj = prj_resp.json()
    ts = await client.post(
        "/api/v1/projects/timesheets",
        headers=ops_h,
        json={
            "project_id": prj["id"],
            "employee_id": str(emp.id),
            "work_date": "2026-12-02",
            "hours": "8.00",
            "hourly_bill_rate_base": "25.0000",
            "is_billable": True,
        },
    )
    assert ts.status_code == 201, ts.text

    ts_list = (await client.get(f"/api/v1/projects/timesheets?project_id={prj['id']}", headers=ops_h)).json()
    assert len(ts_list) == 1 and ts_list[0]["is_billed"] is False

    bill = await client.post(f"/api/v1/projects/{prj['id']}/bill", headers=ops_h)
    assert bill.status_code == 201, bill.text
    assert Decimal(bill.json()["billed_amount_base"]) == Decimal("200.0000")

    ts_after = (await client.get(f"/api/v1/projects/timesheets?project_id={prj['id']}", headers=ops_h)).json()
    assert ts_after[0]["is_billed"] is True

    # 5. MDM Brands, Price Lists, UoM Conversions
    brand = await client.post(
        "/api/v1/mdm/brands",
        headers=h,
        json={"code": "BR-P5", "name_en": "Khmer Tech Co", "name_km": "ខែ្មរតិច"},
    )
    assert brand.status_code == 201, brand.text
    assert any(b["code"] == "BR-P5" for b in (await client.get("/api/v1/mdm/brands", headers=h)).json())

    pl = await client.post(
        "/api/v1/mdm/price-lists",
        headers=h,
        json={
            "name_en": "VIP 2026",
            "customer_tier": "VIP",
            "valid_from": "2026-01-01",
            "items": [{"product_id": fg_prod["id"], "unit_price": "135.0000"}],
        },
    )
    assert pl.status_code == 201 and pl.json()["items_count"] == 1, pl.text
    assert any(p["name_en"] == "VIP 2026" for p in (await client.get("/api/v1/mdm/price-lists", headers=h)).json())

    uoms = (await db_session.execute(select(MdmUom).limit(2))).scalars().all()
    if len(uoms) >= 2:
        conv = await client.post(
            "/api/v1/mdm/uom-conversions",
            headers=h,
            json={"from_uom_id": str(uoms[0].id), "to_uom_id": str(uoms[1].id), "factor": "12.000000"},
        )
        assert conv.status_code == 201, conv.text
        assert len((await client.get("/api/v1/mdm/uom-conversions", headers=h)).json()) >= 1

    # 6. Expense Claim Approve + Pay (with SoD users)
    exp_acct = (
        await db_session.execute(select(AccAccount).where(AccAccount.account_type == "EXPENSE").limit(1))
    ).scalar_one()
    claim = await client.post(
        "/api/v1/expenses/claims",
        headers=emp_h,
        json={
            "expense_account_id": str(exp_acct.id),
            "claim_date": "2026-12-02",
            "category": "Travel",
            "amount_txn": "50.0000",
        },
    )
    assert claim.status_code == 201, claim.text
    claim_id = claim.json()["id"]

    app_claim = await client.post(f"/api/v1/expenses/claims/{claim_id}/approve", headers=mgr_h)
    assert app_claim.status_code == 200, app_claim.text
    pay_claim = await client.post(f"/api/v1/expenses/claims/{claim_id}/pay", headers=ops_h)
    assert pay_claim.status_code == 200 and pay_claim.json()["status"] == "PAID", pay_claim.text

    # 7. Notifications Create, Read, Mark All Read
    n1 = (await client.post("/api/v1/notifications", headers=h, json={"title": "Alert 1", "body": "Body 1"})).json()
    n2 = (await client.post("/api/v1/notifications", headers=h, json={"title": "Alert 2", "body": "Body 2"})).json()
    r1 = await client.post(f"/api/v1/notifications/{n1['id']}/read", headers=h)
    assert r1.status_code == 200 and r1.json()["is_read"] is True
    r_all = await client.post("/api/v1/notifications/mark-all-read", headers=h)
    assert r_all.status_code == 200 and r_all.json()["marked_read"] >= 1
    ntfs = (await client.get("/api/v1/notifications", headers=h)).json()
    assert any(n["id"] == n2["id"] and n["is_read"] is True for n in ntfs)

    # 8. Document Attachments Metadata
    att = await client.post(
        "/api/v1/attachments",
        headers=h,
        json={"entity_type": "EXPENSE_CLAIM", "entity_id": claim_id, "file_name": "receipt.pdf"},
    )
    assert att.status_code == 201, att.text
    atts = (await client.get(f"/api/v1/attachments?entity_type=EXPENSE_CLAIM&entity_id={claim_id}", headers=h)).json()
    assert len(atts) == 1 and atts[0]["file_name"] == "receipt.pdf"
