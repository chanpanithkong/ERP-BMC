"""Integration tests for the CUSTOMER role and `/api/v1/customer-portal/*` endpoints."""

import uuid

import pytest
from httpx import AsyncClient

from tests.conftest import login_as


@pytest.mark.asyncio
async def test_customer_portal_role_isolation_and_e2e_lifecycle(client: AsyncClient):
    # 1. Staff accounts (without CUSTOMER role) are denied access to /customer-portal/*
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    admin_h = {"Authorization": f"Bearer {admin_auth['access_token']}"}
    staff_attempt = await client.get("/api/v1/customer-portal/summary", headers=admin_h)
    assert staff_attempt.status_code == 403

    # 2. Seeded demo customer (`customer` / `Customer@2026!`) logs in with CUSTOMER role only
    cust_auth = await login_as(client, "customer", "Customer@2026!")
    assert cust_auth["user"]["roles"] == ["CUSTOMER"]
    cust_h = {"Authorization": f"Bearer {cust_auth['access_token']}"}

    # Customer cannot access internal staff endpoints (accounting, payroll, IAM users)
    for forbidden_staff_url in ("/api/v1/accounting/accounts", "/api/v1/iam/users", "/api/v1/purchasing/orders"):
        denied = await client.get(forbidden_staff_url, headers=cust_h)
        assert denied.status_code == 403

    # 3. Customer summary & catalog (confidential cost fields never exposed)
    summary_res = await client.get("/api/v1/customer-portal/summary", headers=cust_h)
    assert summary_res.status_code == 200
    summary = summary_res.json()
    assert summary["customer"]["customer_code"] == "CUST-00001"
    cust_id = summary["customer"]["id"]

    cat_res = await client.get("/api/v1/customer-portal/catalog", headers=cust_h)
    assert cat_res.status_code == 200
    items = cat_res.json()["items"]
    assert len(items) >= 2
    assert "standard_cost" not in items[0]
    prod_id = items[0]["id"]

    # 4. Request a Quotation and accept it into a Sales Order
    qt_res = await client.post(
        "/api/v1/customer-portal/quotations",
        headers=cust_h,
        json={"currency": "USD", "valid_days": 15, "lines": [{"product_id": prod_id, "qty": "2"}]},
    )
    assert qt_res.status_code == 201
    qt_id = qt_res.json()["id"]

    acc_res = await client.post(f"/api/v1/customer-portal/quotations/{qt_id}/accept", headers=cust_h)
    assert acc_res.status_code == 201
    converted_so_id = acc_res.json()["sales_order_id"]

    # 5. Place a direct Sales Order & cancel a draft order
    so_res = await client.post(
        "/api/v1/customer-portal/orders",
        headers=cust_h,
        json={"currency": "USD", "lines": [{"product_id": prod_id, "qty": "1"}]},
    )
    assert so_res.status_code == 201
    so_id = so_res.json()["id"]

    cancel_res = await client.post(
        f"/api/v1/customer-portal/orders/{so_id}/cancel",
        headers=cust_h,
        json={"reason": "Changed quantity"},
    )
    assert cancel_res.status_code == 200
    assert cancel_res.json()["status"] == "CANCELLED"

    # 6. Finance Manager creates & posts a Tax Invoice for this customer; Customer pays it via Bakong KHQR!
    fin_auth = await login_as(client, "finance", "Finance@2026!")
    fin_h = {"Authorization": f"Bearer {fin_auth['access_token']}"}
    inv_create = await client.post(
        "/api/v1/sales/invoices",
        headers=fin_h,
        json={
            "customer_id": cust_id,
            "sales_order_id": converted_so_id,
            "invoice_date": "2026-12-15",
            "currency": "USD",
        },
    )
    assert inv_create.status_code == 201
    inv_id = inv_create.json()["id"]

    inv_post = await client.post(f"/api/v1/sales/invoices/{inv_id}/post", headers=fin_h)
    assert inv_post.status_code == 200

    my_invs = await client.get("/api/v1/customer-portal/invoices?status=UNPAID", headers=cust_h)
    assert my_invs.status_code == 200
    assert any(i["id"] == inv_id for i in my_invs.json())

    khqr_res = await client.post(f"/api/v1/customer-portal/invoices/{inv_id}/khqr", headers=cust_h)
    assert khqr_res.status_code == 201
    khqr_data = khqr_res.json()
    assert khqr_data["qr_payload"].startswith("000201")

    pay_res = await client.post(
        f"/api/v1/customer-portal/invoices/{inv_id}/pay-khqr",
        headers=cust_h,
        json={"khqr_id": khqr_data["khqr_id"]},
    )
    assert pay_res.status_code == 200, pay_res.text
    assert pay_res.json()["invoice_status"] == "PAID"

    # Statement reflects invoice & receipt with 0.0000 open AR
    stmt_res = await client.get("/api/v1/customer-portal/statement", headers=cust_h)
    assert stmt_res.status_code == 200
    assert stmt_res.json()["open_ar_balance_usd"] == "0.0000"
    assert len(stmt_res.json()["entries"]) >= 2

    # 7. Self-register a second customer and verify strict cross-customer data isolation (IDOR check)
    suffix = uuid.uuid4().hex[:6]
    reg_res = await client.post(
        "/api/v1/customer-portal/register",
        json={
            "username": f"cust2_{suffix}",
            "email": f"cust2_{suffix}@angkor.kh",
            "password": "Customer2@2026!",
            "full_name_en": "Angkor Shop",
            "full_name_km": "ហាងអង្គរ",
            "province": "Siem Reap",
        },
    )
    assert reg_res.status_code == 201
    cust2_h = {"Authorization": f"Bearer {reg_res.json()['access_token']}"}

    # Customer 2 cannot view Customer 1's invoice or tax-invoice PDF
    idor_inv = await client.get(f"/api/v1/customer-portal/invoices/{inv_id}", headers=cust2_h)
    assert idor_inv.status_code == 404
    idor_pdf = await client.get(f"/api/v1/documents/tax-invoice/{inv_id}/pdf", headers=cust2_h)
    assert idor_pdf.status_code == 404
