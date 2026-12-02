from datetime import date
from decimal import Decimal

import pyotp
import pytest
from httpx import AsyncClient

from tests.conftest import login_as


@pytest.mark.asyncio
async def test_fifo_cost_layers_and_two_step_warehouse_transfer(client: AsyncClient):
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    fin_auth = await login_as(client, "finance", "Finance@2026!")
    admin_h = {"Authorization": f"Bearer {admin_auth['access_token']}"}
    fin_h = {"Authorization": f"Bearer {fin_auth['access_token']}"}

    wh1_id = (await client.get("/api/v1/wms/warehouses", headers=admin_h)).json()[0]["id"]
    wh2 = (
        await client.post(
            "/api/v1/wms/warehouses",
            headers=admin_h,
            json={"code": "WH-SR", "name_en": "Siem Reap Branch Warehouse"},
        )
    ).json()
    wh2_id = wh2["id"]

    prods = (await client.get("/api/v1/mdm/products", headers=admin_h)).json()["items"]
    prn = next(p for p in prods if p["sku"] == "PRN-002")  # FIFO product
    cust = (await client.get("/api/v1/crm/customers", headers=admin_h)).json()["items"][0]

    # Receive 5 @ $70.00 then 5 @ $90.00 into WH1
    await client.post(
        "/api/v1/inventory/adjustments",
        headers=admin_h,
        json={"warehouse_id": wh1_id, "product_id": prn["id"], "qty_delta": "5", "unit_cost_base": "70.0000", "reason_code": "OPENING"},
    )
    await client.post(
        "/api/v1/inventory/adjustments",
        headers=admin_h,
        json={"warehouse_id": wh1_id, "product_id": prn["id"], "qty_delta": "5", "unit_cost_base": "90.0000", "reason_code": "OPENING"},
    )

    # Create SO for 7 units, confirm (reserves 7), create Delivery, post Delivery -> COGS must be 5*70 + 2*90 = 530.0000
    so = (
        await client.post(
            "/api/v1/sales/orders",
            headers=admin_h,
            json={
                "customer_id": cust["id"],
                "warehouse_id": wh1_id,
                "order_date": "2026-12-02",
                "lines": [{"product_id": prn["id"], "qty": "7", "unit_price_txn": "120.0000", "tax_rate_pct": "10"}],
            },
        )
    ).json()
    conf = await client.post(f"/api/v1/sales/orders/{so['id']}/confirm", headers=admin_h)
    assert conf.status_code == 200

    do = (
        await client.post(
            "/api/v1/sales/deliveries",
            headers=admin_h,
            json={"sales_order_id": so["id"], "delivery_date": "2026-12-02"},
        )
    ).json()
    do_post = await client.post(f"/api/v1/sales/deliveries/{do['id']}/post", headers=fin_h)
    assert do_post.status_code == 200
    assert Decimal(do_post.json()["total_cogs_base"]) == Decimal("530.0000")

    # 2-Step Warehouse Transfer of 2 remaining units ($90 each) from WH1 -> WH2
    trf = (
        await client.post(
            "/api/v1/wms/transfers",
            headers=admin_h,
            json={"from_warehouse_id": wh1_id, "to_warehouse_id": wh2_id, "product_id": prn["id"], "qty": "2"},
        )
    ).json()
    assert trf["status"] == "IN_TRANSIT"
    assert Decimal(trf["unit_cost"]) == Decimal("90.0000")

    rcv = (await client.post(f"/api/v1/wms/transfers/{trf['id']}/receive", headers=admin_h)).json()
    assert rcv["status"] == "RECEIVED"


@pytest.mark.asyncio
async def test_mfa_lockout_and_confidentiality_masking(client: AsyncClient):
    # Enroll TOTP MFA for cashier
    cash_auth = await login_as(client, "cashier", "Cashier@2026!")
    cash_h = {"Authorization": f"Bearer {cash_auth['access_token']}"}
    enroll = (await client.post("/api/v1/auth/mfa/enroll", headers=cash_h)).json()
    uri = enroll["provisioning_uri"]
    secret = uri.split("secret=")[1].split("&")[0]
    code = pyotp.TOTP(secret).now()
    verify = await client.post("/api/v1/auth/mfa/verify", headers=cash_h, json={"code": code})
    assert verify.status_code == 200

    # Login without TOTP fails 401; with valid TOTP succeeds 200
    no_otp = await client.post("/api/v1/auth/login", json={"username_or_email": "cashier", "password": "Cashier@2026!"})
    assert no_otp.status_code == 401
    with_otp = await client.post(
        "/api/v1/auth/login",
        json={"username_or_email": "cashier", "password": "Cashier@2026!", "totp_code": pyotp.TOTP(secret).now()},
    )
    assert with_otp.status_code == 200

    # 5 failed login attempts trigger 423 ERR_ACCOUNT_LOCKED
    for i in range(4):
        r = await client.post("/api/v1/auth/login", json={"username_or_email": "accountant", "password": "WrongPassword!"})
        assert r.status_code == 401
    r5 = await client.post("/api/v1/auth/login", json={"username_or_email": "accountant", "password": "WrongPassword!"})
    assert r5.status_code == 423
    assert r5.json()["error"]["code"] == "ACCOUNT_LOCKED"

    # Confidentiality masking: Admin (Owner) sees salary; Cashier sees ***MASKED*** on product standard_cost (FR-020)
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    admin_h = {"Authorization": f"Bearer {admin_auth['access_token']}"}
    emps = (await client.get("/api/v1/hr/employees", headers=admin_h)).json()
    assert emps[0]["base_salary"] == "1000.0000"

    cash_prods = (await client.get("/api/v1/mdm/products", headers=cash_h)).json()["items"]
    assert cash_prods[0]["standard_cost"] == "***MASKED***"

    cash_hr = await client.get("/api/v1/hr/employees", headers=cash_h)
    assert cash_hr.status_code == 403


@pytest.mark.asyncio
async def test_fixed_asset_depreciation_manufacturing_and_reports(client: AsyncClient):
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    fin_auth = await login_as(client, "finance", "Finance@2026!")
    admin_h = {"Authorization": f"Bearer {admin_auth['access_token']}"}
    fin_h = {"Authorization": f"Bearer {fin_auth['access_token']}"}

    # Fixed Asset Depreciation (Section 18.3: $24,000 cost, $4,000 salvage, 60 months -> $333.3333)
    fa = await client.post(
        "/api/v1/fixed-assets",
        headers=fin_h,
        json={
            "name_en": "Delivery Van",
            "acquisition_date": "2026-12-01",
            "acquisition_cost_base": "24000.0000",
            "salvage_value_base": "4000.0000",
            "useful_life_months": 60,
        },
    )
    assert fa.status_code == 201
    depr = await client.post("/api/v1/fixed-assets/depreciation/run?posting_date=2026-12-02", headers=fin_h)
    assert depr.status_code == 200
    assert Decimal(depr.json()["total_depreciation_base"]) == Decimal("333.3333")

    # Cash Flow, Account Ledger Drill-down, and XLSX/CSV Reports Export
    cf = await client.get("/api/v1/accounting/statements/cash-flow", headers=fin_h)
    assert cf.status_code == 200

    rpt_xlsx = await client.get("/api/v1/reports/RPT-016/export?fmt=xlsx", headers=fin_h)
    assert rpt_xlsx.status_code == 200
    assert "spreadsheetml" in rpt_xlsx.headers["content-type"]

    rpt_csv = await client.get("/api/v1/reports/RPT-016/export?fmt=csv", headers=fin_h)
    assert rpt_csv.status_code == 200
    assert "text/csv" in rpt_csv.headers["content-type"]

    # Dashboard KPIs
    dash = await client.get("/api/v1/dashboard/summary", headers=admin_h)
    assert dash.status_code == 200
    assert "kpis" in dash.json()
