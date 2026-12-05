from decimal import Decimal
import pytest
from httpx import AsyncClient

from tests.conftest import login_as


@pytest.mark.asyncio
async def test_phase10_journal_reversal_tax_ledger_and_purchase_return(client: AsyncClient):
    fin_auth = await login_as(client, "finance", "Finance@2026!")
    h = {"Authorization": f"Bearer {fin_auth['access_token']}"}
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    admin_h = {"Authorization": f"Bearer {admin_auth['access_token']}"}

    # 1. Post a Manual Journal Entry -> Reverse it -> Verify Trial Balance stays balanced
    je = await client.post(
        "/api/v1/accounting/journals/post",
        headers=h,
        json={
            "posting_date": "2026-12-05",
            "description": "Phase 10 Accrual Entry",
            "lines": [
                {"account_code": "6210", "debit_base": "120.0000", "credit_base": "0"},
                {"account_code": "1120", "debit_base": "0", "credit_base": "120.0000"},
            ],
        },
    )
    assert je.status_code == 201, je.text
    je_id = je.json()["id"]

    rev = await client.post(
        f"/api/v1/accounting/journals/{je_id}/reverse",
        headers=h,
        json={"reversal_date": "2026-12-05", "reason": "Phase 10 reversal verification"},
    )
    assert rev.status_code == 200 and rev.json()["status"] == "POSTED", rev.text

    tb = (await client.get("/api/v1/accounting/statements/trial-balance", headers=h)).json()
    assert tb["balanced"] is True and Decimal(tb["total_debit"]) == Decimal(tb["total_credit"])

    # 2. Tax Ledger endpoint (/accounting/tax-ledger)
    tax_ledger = await client.get("/api/v1/accounting/tax-ledger", headers=h)
    assert tax_ledger.status_code == 200

    # 3. Purchase Return Create -> Post (requires stock in warehouse first)
    wh = (await client.get("/api/v1/warehouse/warehouses", headers=admin_h)).json()[0]
    sup = (await client.get("/api/v1/purchasing/suppliers", headers=h)).json()[0]
    prod = (await client.get("/api/v1/mdm/products", headers=admin_h)).json()["items"][0]

    adj = await client.post(
        "/api/v1/inventory/adjustments",
        headers=admin_h,
        json={"warehouse_id": wh["id"], "product_id": prod["id"], "qty_delta": "5", "unit_cost_base": "50.0000", "reason_code": "OPENING"},
    )
    assert adj.status_code == 201, adj.text

    pret = await client.post(
        "/api/v1/purchasing/returns",
        headers=h,
        json={
            "supplier_id": sup["id"],
            "warehouse_id": wh["id"],
            "return_date": "2026-12-05",
            "lines": [{"product_id": prod["id"], "qty_returned": "2", "unit_cost_base": "50.0000"}],
        },
    )
    assert pret.status_code == 201, pret.text
    pret_id = pret.json()["id"]

    post_ret = await client.post(f"/api/v1/purchasing/returns/{pret_id}/post?warehouse_id={wh['id']}", headers=h)
    assert post_ret.status_code == 200 and post_ret.json()["status"] == "POSTED", post_ret.text
