from decimal import Decimal

import pytest
from httpx import AsyncClient

from tests.conftest import login_as


@pytest.mark.asyncio
async def test_all_32_reports_export_and_idempotency_guard(client: AsyncClient):
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    fin_auth = await login_as(client, "finance", "Finance@2026!")
    h = {"Authorization": f"Bearer {admin_auth['access_token']}"}
    fin_h = {"Authorization": f"Bearer {fin_auth['access_token']}"}

    # Test Idempotency-Key replay and mismatch on GL journal posting
    idem_key = "test-idem-je-001"
    payload1 = {
        "posting_date": "2026-12-02",
        "description": "Idempotent Rent Entry",
        "lines": [
            {"account_code": "6210", "debit_base": "250.0000", "credit_base": "0"},
            {"account_code": "1120", "debit_base": "0", "credit_base": "250.0000"},
        ],
    }
    r1 = await client.post("/api/v1/accounting/journals/post", headers={**fin_h, "Idempotency-Key": idem_key}, json=payload1)
    assert r1.status_code == 201
    r2 = await client.post("/api/v1/accounting/journals/post", headers={**fin_h, "Idempotency-Key": idem_key}, json=payload1)
    assert r2.status_code == 201 and r2.json()["je_no"] == r1.json()["je_no"]

    payload_diff = {**payload1, "description": "Tampered Payload"}
    r3 = await client.post("/api/v1/accounting/journals/post", headers={**fin_h, "Idempotency-Key": idem_key}, json=payload_diff)
    assert r3.status_code == 422 and r3.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"

    # Export all 32 reports cleanly
    reports = (await client.get("/api/v1/reports", headers=h)).json()
    assert len(reports) == 32
    for meta in reports:
        res = await client.get(f"/api/v1/reports/{meta['id']}/export?fmt=json", headers=h)
        assert res.status_code == 200, meta["id"]
        assert "headers" in res.json() and "rows" in res.json()

    # Check RPT-030 GDT summary & RPT-032 CSV
    gdt = (await client.get("/api/v1/reports/RPT-030/export?fmt=json", headers=h)).json()
    assert any(row[0] == "Net VAT Payable" for row in gdt["rows"])
    csv_32 = await client.get("/api/v1/reports/RPT-032/export?fmt=csv", headers=h)
    assert csv_32.status_code == 200


@pytest.mark.asyncio
async def test_period_close_retained_earnings_rollover_pr28(client: AsyncClient):
    fin_auth = await login_as(client, "finance", "Finance@2026!")
    fin_h = {"Authorization": f"Bearer {fin_auth['access_token']}"}

    # Post revenue ($1000) & expense ($300) into 2026-10
    r_rev = await client.post(
        "/api/v1/accounting/journals/post",
        headers=fin_h,
        json={
            "posting_date": "2026-10-15",
            "description": "Oct Service Revenue",
            "lines": [
                {"account_code": "1120", "debit_base": "1000.0000", "credit_base": "0"},
                {"account_code": "4200", "debit_base": "0", "credit_base": "1000.0000"},
            ],
        },
    )
    assert r_rev.status_code == 201
    r_exp = await client.post(
        "/api/v1/accounting/journals/post",
        headers=fin_h,
        json={
            "posting_date": "2026-10-20",
            "description": "Oct Office Utilities",
            "lines": [
                {"account_code": "6210", "debit_base": "300.0000", "credit_base": "0"},
                {"account_code": "1120", "debit_base": "0", "credit_base": "300.0000"},
            ],
        },
    )
    assert r_exp.status_code == 201

    periods = (await client.get("/api/v1/org/periods", headers=fin_h)).json()
    oct_period = next(p for p in periods if p["period_code"] == "2026-10")

    close = await client.post(
        "/api/v1/accounting/period-close",
        headers=fin_h,
        json={"period_id": oct_period["id"], "close_pnl_to_retained_earnings": True, "notes": "Monthly close"},
    )
    assert close.status_code == 201
    data = close.json()
    assert data["status"] == "LOCKED"
    assert Decimal(data["net_income_rolled_base"]) == Decimal("700.0000")
    assert data["closing_je_id"] is not None

    # Posting into LOCKED period fails
    fail = await client.post(
        "/api/v1/accounting/journals/post",
        headers=fin_h,
        json={
            "posting_date": "2026-10-25",
            "description": "After Lock",
            "lines": [
                {"account_code": "6210", "debit_base": "10.0000", "credit_base": "0"},
                {"account_code": "1120", "debit_base": "0", "credit_base": "10.0000"},
            ],
        },
    )
    assert fail.status_code == 422 and fail.json()["error"]["code"] == "ERR_PERIOD_CLOSED"
