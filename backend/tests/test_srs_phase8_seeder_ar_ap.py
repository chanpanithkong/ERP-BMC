from decimal import Decimal
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.crm.models import CrmCustomer
from app.modules.hr.models import HrEmployee
from app.modules.purchasing.models import PurOrder, PurSupplierBill
from app.seed_year import seed_multi_year_data
from tests.conftest import login_as


@pytest.mark.asyncio
async def test_phase8_seed_multi_year_compatibility_and_ar_ap_payments(
    client: AsyncClient, db_session: AsyncSession
):
    # 1. Verify multi-year realistic Cambodia data seeder (seed_year.py) runs cleanly against SRS v1.0 schema
    seed_res = await seed_multi_year_data(db_session, years=(2026,))
    assert seed_res["status"] == "seeded_multi_year" and 2026 in seed_res["seeded_years"]

    fin_auth = await login_as(client, "finance", "Finance@2026!")
    h = {"Authorization": f"Bearer {fin_auth['access_token']}"}
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    admin_h = {"Authorization": f"Bearer {admin_auth['access_token']}"}

    banks = (await client.get("/api/v1/cash/accounts", headers=h)).json()
    assert len(banks) >= 1
    bank_id = banks[0]["id"]

    # 2. Verify AR Receipt endpoint (POST /receivables/receipts) + Idempotency against an open invoice
    aging_ar = (await client.get("/api/v1/receivables/aging", headers=h)).json()
    if not aging_ar:
        # Fallback: generate open invoice from project billing if all 2026 invoices were settled
        u = await client.post(
            "/api/v1/auth/users",
            headers=admin_h,
            json={
                "username": "p8_ops",
                "email": "p8ops@ictbmc.com",
                "full_name_en": "Phase 8 Ops",
                "password": "StrongUser@2026!",
                "role_codes": ["PROJECT_MANAGER", "ACCOUNTANT"],
            },
        )
        assert u.status_code == 201
        ops_h = {"Authorization": f"Bearer {(await login_as(client, 'p8_ops', 'StrongUser@2026!'))['access_token']}"}
        cust = (await db_session.execute(select(CrmCustomer).limit(1))).scalar_one()
        emp = (await db_session.execute(select(HrEmployee).limit(1))).scalar_one()
        prj = (await client.post("/api/v1/projects", headers=ops_h, json={"name_en": "P8 AR", "customer_id": str(cust.id), "budget_base": "500.0000", "start_date": "2026-12-01"})).json()
        await client.post("/api/v1/projects/timesheets", headers=ops_h, json={"project_id": prj["id"], "employee_id": str(emp.id), "work_date": "2026-12-02", "hours": "4.00", "hourly_bill_rate_base": "50.0000", "is_billable": True})
        inv_id = (await client.post(f"/api/v1/projects/{prj['id']}/bill", headers=ops_h)).json()["invoice_id"]
        assert (await client.post(f"/api/v1/sales/invoices/{inv_id}/post", headers=h)).status_code == 200
        aging_ar = (await client.get("/api/v1/receivables/aging", headers=h)).json()

    assert len(aging_ar) >= 1 and "customer_id" in aging_ar[0]
    target_inv = aging_ar[0]
    ar_payload = {
        "payment_type": "RECEIPT",
        "partner_type": "CUSTOMER",
        "partner_id": target_inv["customer_id"],
        "bank_account_id": bank_id,
        "payment_date": "2026-12-05",
        "currency": target_inv["currency"],
        "fx_rate_to_base": "1.00000000",
        "amount_txn": target_inv["balance_due_txn"],
        "allocations": [{"target_id": target_inv["id"], "allocated_txn": target_inv["balance_due_txn"]}],
    }
    rcpt = await client.post("/api/v1/receivables/receipts", headers={**h, "Idempotency-Key": "p8-ar-001"}, json=ar_payload)
    assert rcpt.status_code == 201, rcpt.text
    rcpt_replay = await client.post("/api/v1/receivables/receipts", headers={**h, "Idempotency-Key": "p8-ar-001"}, json=ar_payload)
    assert rcpt_replay.status_code == 201 and rcpt_replay.json()["id"] == rcpt.json()["id"]

    # 3. Verify AP Vendor Payment endpoint (POST /payables/payments)
    aging_ap = (await client.get("/api/v1/payables/aging", headers=h)).json()
    if aging_ap:
        target_bill = aging_ap[0]
        assert "supplier_id" in target_bill
        ap_pay = await client.post(
            "/api/v1/payables/payments",
            headers={**h, "Idempotency-Key": "p8-ap-001"},
            json={
                "payment_type": "VENDOR_PAYMENT",
                "partner_type": "SUPPLIER",
                "partner_id": target_bill["supplier_id"],
                "bank_account_id": bank_id,
                "payment_date": "2026-12-05",
                "currency": target_bill["currency"],
                "fx_rate_to_base": "1.00000000",
                "amount_txn": target_bill["balance_due_txn"],
                "allocations": [{"target_id": target_bill["id"], "allocated_txn": target_bill["balance_due_txn"]}],
            },
        )
        assert ap_pay.status_code == 201 and Decimal(ap_pay.json()["amount_base"]) > Decimal("0"), ap_pay.text

    # 4. Verify Trial Balance stays strictly balanced after full year seed + AR/AP payments
    tb = (await client.get("/api/v1/accounting/statements/trial-balance", headers=h)).json()
    assert tb["balanced"] is True
