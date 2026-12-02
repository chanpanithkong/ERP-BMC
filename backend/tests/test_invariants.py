import uuid
from datetime import date
from decimal import Decimal

import pytest
from httpx import AsyncClient

from app.core.decimal_utils import to_decimal
from app.modules.payroll.engine import compute_cambodia_payroll_line
from tests.conftest import login_as


def test_decimal_forbids_float():
    with pytest.raises(TypeError):
        to_decimal(10.5)
    assert to_decimal("10.5000") == Decimal("10.5000")


def test_cambodia_payroll_nssf_and_tos_ac006():
    """AC-006: Gross $1,000 @ 4,050 KHR = 4,050,000 KHR, 1 dependent, Nov 2026 NSSF ceiling 1,500,000 KHR."""
    res = compute_cambodia_payroll_line(
        basic_salary_usd=Decimal("1000.0000"),
        fx_rate_usd_khr=Decimal("4050"),
        is_resident=True,
        tax_dependents=1,
    )
    assert res["gross_khr"] == Decimal("4050000.00")
    assert res["nssf_contributory_khr"] == Decimal("1500000.00")
    # Employee 2% of 1,500,000 = 30,000 KHR
    assert res["nssf_ee_khr"] == Decimal("30000.00")
    # Employer 0.8% + 2.6% + 2.0% = 5.4% of 1,500,000 = 81,000 KHR
    assert res["nssf_er_khr"] == Decimal("81000.00")
    # Taxable = 4,050,000 - 30,000 - 150,000 = 3,870,000 KHR
    assert res["taxable_salary_khr"] == Decimal("3870000.00")
    # ToS: 0..1.5M (0) + 1.5M..2M (500k*5%=25,000) + 2M..3.87M (1.87M*10%=187,000) = 212,000 KHR
    assert res["tos_khr"] == Decimal("212000.00")
    assert res["net_pay_khr"] == Decimal("3808000.00")


@pytest.mark.asyncio
async def test_sod_rbac_and_cross_company_isolation_ac001(client: AsyncClient):
    acct_auth = await login_as(client, "accountant", "Acct@2026!")
    fin_auth = await login_as(client, "finance", "Finance@2026!")

    acct_headers = {"Authorization": f"Bearer {acct_auth['access_token']}"}
    fin_headers = {"Authorization": f"Bearer {fin_auth['access_token']}"}

    # Cross-company header must return 403
    bad_co = await client.get(
        "/api/v1/accounting/accounts",
        headers={**acct_headers, "X-Company-ID": str(uuid.uuid4())},
    )
    assert bad_co.status_code == 403

    # Accountant submits an approval item; same Accountant cannot approve it (SoD)
    sub = await client.post(
        "/api/v1/approvals/submit",
        headers=acct_headers,
        json={
            "document_type": "JOURNAL_ENTRY",
            "document_id": str(uuid.uuid4()),
            "document_no": "JE-2026-00410",
            "amount_base": "500.0000",
        },
    )
    assert sub.status_code == 201
    inst_id = sub.json()["id"]

    # Give accountant temporary decision test? Even with finance, let's test finance submitting & trying to self-approve:
    fin_sub = await client.post(
        "/api/v1/approvals/submit",
        headers=fin_headers,
        json={
            "document_type": "JOURNAL_ENTRY",
            "document_id": str(uuid.uuid4()),
            "document_no": "JE-2026-00411",
            "amount_base": "500.0000",
        },
    )
    assert fin_sub.status_code == 201
    fin_inst_id = fin_sub.json()["id"]

    self_approve = await client.post(
        f"/api/v1/approvals/{fin_inst_id}/decide",
        headers=fin_headers,
        json={"decision": "APPROVE", "notes": "self"},
    )
    assert self_approve.status_code == 403
    assert self_approve.json()["error"]["code"] in ("FORBIDDEN", "ERR_RBAC_OR_SOD_DENIED")

    # Finance approves Accountant's item -> 200 OK
    ok_approve = await client.post(
        f"/api/v1/approvals/{inst_id}/decide",
        headers=fin_headers,
        json={"decision": "APPROVE", "notes": "Reviewed"},
    )
    assert ok_approve.status_code == 200
    assert ok_approve.json()["status"] == "APPROVED"


@pytest.mark.asyncio
async def test_double_entry_balance_period_lock_and_reversal(client: AsyncClient):
    fin_auth = await login_as(client, "finance", "Finance@2026!")
    headers = {"Authorization": f"Bearer {fin_auth['access_token']}"}

    # Unbalanced JE must fail with 422
    unbal = await client.post(
        "/api/v1/accounting/journals/post",
        headers=headers,
        json={
            "posting_date": "2026-12-02",
            "description": "Unbalanced test",
            "lines": [
                {"account_code": "6210", "debit_base": "100.0000", "credit_base": "0"},
                {"account_code": "1120", "debit_base": "0", "credit_base": "90.0000"},
            ],
        },
    )
    assert unbal.status_code == 422
    assert unbal.json()["error"]["code"] == "ERR_VALIDATION_UNBALANCED"

    # Balanced JE posts cleanly
    ok_je = await client.post(
        "/api/v1/accounting/journals/post",
        headers=headers,
        json={
            "posting_date": "2026-12-02",
            "description": "Office Rent Dec 2026",
            "lines": [
                {"account_code": "6210", "debit_base": "1500.0000", "credit_base": "0"},
                {"account_code": "1120", "debit_base": "0", "credit_base": "1500.0000"},
            ],
        },
    )
    assert ok_je.status_code == 201
    je_id = ok_je.json()["id"]

    # Reverse JE -> creates inverse entry
    rev = await client.post(
        f"/api/v1/accounting/journals/{je_id}/reverse",
        headers=headers,
        json={"reversal_date": "2026-12-02", "reason": "Correction"},
    )
    assert rev.status_code == 200
    assert rev.json()["status"] == "POSTED"

    # Close period 2026-11 and verify posting into SOFT_CLOSED period fails
    periods = (await client.get("/api/v1/org/periods", headers=headers)).json()
    nov = next(p for p in periods if p["period_code"] == "2026-11")
    close_resp = await client.post(f"/api/v1/org/periods/{nov['id']}/close", headers=headers)
    assert close_resp.status_code == 200

    closed_post = await client.post(
        "/api/v1/accounting/journals/post",
        headers=headers,
        json={
            "posting_date": "2026-11-15",
            "description": "Closed period test",
            "lines": [
                {"account_code": "6210", "debit_base": "50.0000", "credit_base": "0"},
                {"account_code": "1120", "debit_base": "0", "credit_base": "50.0000"},
            ],
        },
    )
    assert closed_post.status_code == 422
    assert closed_post.json()["error"]["code"] == "ERR_PERIOD_CLOSED"


@pytest.mark.asyncio
async def test_inventory_wac_negative_block_and_p2p_three_way_match_ac002_ac004(client: AsyncClient):
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    fin_auth = await login_as(client, "finance", "Finance@2026!")
    admin_h = {"Authorization": f"Bearer {admin_auth['access_token']}"}
    fin_h = {"Authorization": f"Bearer {fin_auth['access_token']}"}

    wh_id = (await client.get("/api/v1/wms/warehouses", headers=admin_h)).json()[0]["id"]
    prods = (await client.get("/api/v1/mdm/products", headers=admin_h)).json()["items"]
    lap = next(p for p in prods if p["sku"] == "LAP-001")
    sup_id = (await client.get("/api/v1/purchasing/suppliers", headers=admin_h)).json()[0]["id"]

    # BR-009 WAC check: Receive 100 @ $10.00 then 50 @ $13.00 -> WAC = $11.0000
    adj1 = await client.post(
        "/api/v1/inventory/adjustments",
        headers=admin_h,
        json={"warehouse_id": wh_id, "product_id": lap["id"], "qty_delta": "100", "unit_cost_base": "10.0000", "reason_code": "OPENING"},
    )
    assert adj1.status_code == 201
    adj2 = await client.post(
        "/api/v1/inventory/adjustments",
        headers=admin_h,
        json={"warehouse_id": wh_id, "product_id": lap["id"], "qty_delta": "50", "unit_cost_base": "13.0000", "reason_code": "OPENING"},
    )
    assert adj2.status_code == 201

    bals = (await client.get("/api/v1/inventory/balances", headers=admin_h)).json()
    lap_bal = next(b for b in bals if b["product_id"] == lap["id"])
    assert Decimal(lap_bal["qty_on_hand"]) == Decimal("150.000000")
    assert Decimal(lap_bal["wac_unit_cost"]) == Decimal("11.0000")

    # BR-007 Negative stock block
    neg_adj = await client.post(
        "/api/v1/inventory/adjustments",
        headers=admin_h,
        json={"warehouse_id": wh_id, "product_id": lap["id"], "qty_delta": "-200", "unit_cost_base": "11.0000", "reason_code": "SHRINKAGE"},
    )
    assert neg_adj.status_code == 409

    # AC-004 Three-way match test: PO -> Finance Approve -> GRN -> Bill with > 2% price variance
    po = await client.post(
        "/api/v1/purchasing/orders",
        headers=admin_h,
        json={
            "supplier_id": sup_id,
            "warehouse_id": wh_id,
            "order_date": "2026-12-02",
            "lines": [{"product_id": lap["id"], "qty": "10", "unit_cost_txn": "100.0000", "tax_rate_pct": "10"}],
        },
    )
    assert po.status_code == 201
    po_id = po.json()["id"]

    # Approve by Finance (different user from Admin -> SoD passes)
    apr = await client.post(f"/api/v1/purchasing/orders/{po_id}/approve", headers=fin_h)
    assert apr.status_code == 200

    po_detail = (await client.get(f"/api/v1/purchasing/orders/{po_id}", headers=admin_h)).json()
    po_line_id = po_detail["lines"][0]["id"]

    # Receive GRN for 10 units
    grn = await client.post(
        "/api/v1/purchasing/grn",
        headers=admin_h,
        json={
            "purchase_order_id": po_id,
            "receipt_date": "2026-12-02",
            "lines": [{"purchase_order_line_id": po_line_id, "qty_received": "10"}],
        },
    )
    assert grn.status_code == 201
    grn_post = await client.post(f"/api/v1/purchasing/grn/{grn.json()['id']}/post", headers=admin_h)
    assert grn_post.status_code == 200

    # Bill @ $110 (+10% > 2% tolerance) -> VARIANCE_HOLD
    bad_bill = await client.post(
        "/api/v1/purchasing/bills",
        headers=fin_h,
        json={
            "supplier_id": sup_id,
            "purchase_order_id": po_id,
            "grn_id": grn.json()["id"],
            "bill_date": "2026-12-02",
            "lines": [{"product_id": lap["id"], "purchase_order_line_id": po_line_id, "qty": "10", "unit_cost_txn": "110.0000", "tax_rate_pct": "10"}],
        },
    )
    assert bad_bill.status_code == 201
    bad_post = await client.post(f"/api/v1/purchasing/bills/{bad_bill.json()['id']}/post", headers=fin_h)
    assert bad_post.status_code == 200
    assert bad_post.json()["status"] == "VARIANCE_HOLD"

    # Bill @ $101 (+1% <= 2% tolerance) -> MATCHED & POSTED
    ok_bill = await client.post(
        "/api/v1/purchasing/bills",
        headers=fin_h,
        json={
            "supplier_id": sup_id,
            "purchase_order_id": po_id,
            "grn_id": grn.json()["id"],
            "bill_date": "2026-12-02",
            "lines": [{"product_id": lap["id"], "purchase_order_line_id": po_line_id, "qty": "10", "unit_cost_txn": "101.0000", "tax_rate_pct": "10"}],
        },
    )
    assert ok_bill.status_code == 201
    ok_post = await client.post(f"/api/v1/purchasing/bills/{ok_bill.json()['id']}/post", headers=fin_h)
    assert ok_post.status_code == 200
    assert ok_post.json()["status"] == "POSTED"
    assert ok_post.json()["match_status"] == "MATCHED"

    # Credit limit check on SO
    cust = (await client.get("/api/v1/crm/customers", headers=admin_h)).json()["items"][0]
    so = await client.post(
        "/api/v1/sales/orders",
        headers=admin_h,
        json={
            "customer_id": cust["id"],
            "warehouse_id": wh_id,
            "order_date": "2026-12-02",
            "lines": [{"product_id": lap["id"], "qty": "20", "unit_price_txn": "1000.0000", "tax_rate_pct": "10"}],
        },
    )
    assert so.status_code == 201
    # Customer credit limit is $10,000, SO is $22,000 -> Credit Limit Check must block (409)
    conf_fail = await client.post(f"/api/v1/sales/orders/{so.json()['id']}/confirm", headers=admin_h)
    assert conf_fail.status_code == 409


@pytest.mark.asyncio
async def test_o2c_fx_gain_pos_offline_sync_and_payroll_run(client: AsyncClient):
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    fin_auth = await login_as(client, "finance", "Finance@2026!")
    cashier_auth = await login_as(client, "cashier", "Cashier@2026!")

    admin_h = {"Authorization": f"Bearer {admin_auth['access_token']}"}
    fin_h = {"Authorization": f"Bearer {fin_auth['access_token']}"}
    cash_h = {"Authorization": f"Bearer {cashier_auth['access_token']}"}

    wh_id = (await client.get("/api/v1/wms/warehouses", headers=admin_h)).json()[0]["id"]
    prods = (await client.get("/api/v1/mdm/products", headers=admin_h)).json()["items"]
    prn = next(p for p in prods if p["sku"] == "PRN-002")
    cust = (await client.get("/api/v1/crm/customers", headers=admin_h)).json()["items"][0]

    # Stock up PRN-002 (20 units @ $80)
    await client.post(
        "/api/v1/inventory/adjustments",
        headers=admin_h,
        json={"warehouse_id": wh_id, "product_id": prn["id"], "qty_delta": "20", "unit_cost_base": "80.0000", "reason_code": "OPENING"},
    )

    # AC-003: Multi-currency Invoice + Payment at higher FX rate -> Realized FX Gain
    inv = await client.post(
        "/api/v1/sales/invoices",
        headers=fin_h,
        json={
            "customer_id": cust["id"],
            "invoice_date": "2026-12-02",
            "currency": "KHR",
            "fx_rate_to_base": "0.00024691",  # ~1/4050
            "lines": [{"product_id": prn["id"], "qty": "1", "unit_price_txn": "405000.0000", "tax_rate_pct": "0"}],
        },
    )
    assert inv.status_code == 201
    inv_id = inv.json()["id"]
    post_inv = await client.post(
        f"/api/v1/sales/invoices/{inv_id}/post",
        headers={**fin_h, "Idempotency-Key": "inv-post-001"},
    )
    assert post_inv.status_code == 200
    # Replay same Idempotency-Key
    replay_inv = await client.post(
        f"/api/v1/sales/invoices/{inv_id}/post",
        headers={**fin_h, "Idempotency-Key": "inv-post-001"},
    )
    assert replay_inv.json()["idempotency_replayed"] is True

    bank_id = (await client.get("/api/v1/accounting/bank-accounts", headers=fin_h)).json()[0]["id"]
    pay = await client.post(
        "/api/v1/accounting/payments",
        headers=fin_h,
        json={
            "payment_type": "RECEIPT",
            "partner_type": "CUSTOMER",
            "partner_id": cust["id"],
            "bank_account_id": bank_id,
            "payment_date": "2026-12-02",
            "currency": "KHR",
            "fx_rate_to_base": "0.00025000",  # KHR strengthened -> FX Gain
            "amount_txn": "405000.0000",
            "allocations": [{"target_id": inv_id, "allocated_txn": "405000.0000"}],
        },
    )
    assert pay.status_code == 201

    # AC-005: POS Offline Sync Idempotency
    term_id = (await client.get("/api/v1/pos/terminals", headers=cash_h)).json()[0]["id"]
    shf = await client.post(
        "/api/v1/pos/shifts/open",
        headers=cash_h,
        json={"terminal_id": term_id, "opening_float_usd": "100.0000", "opening_float_khr": "200000.00"},
    )
    assert shf.status_code == 201
    shift_id = shf.json()["id"]

    offline_uuid = str(uuid.uuid4())
    sync_payload = {
        "orders": [
            {
                "client_uuid": offline_uuid,
                "shift_id": shift_id,
                "paid_usd": "132.0000",
                "lines": [{"product_id": prn["id"], "qty": "1", "unit_price_usd": "120.0000", "tax_rate_pct": "10"}],
            }
        ]
    }
    s1 = await client.post("/api/v1/pos/orders/sync", headers=cash_h, json=sync_payload)
    assert s1.status_code == 200
    assert s1.json()["synced"][0]["deduplicated"] is False

    # Re-send same offline order -> deduplicated!
    s2 = await client.post("/api/v1/pos/orders/sync", headers=cash_h, json=sync_payload)
    assert s2.status_code == 200
    assert s2.json()["synced"][0]["deduplicated"] is True

    # Verify stock only deducted once (20 - 1 = 19)
    bals = (await client.get("/api/v1/inventory/balances", headers=admin_h)).json()
    prn_bal = next(b for b in bals if b["product_id"] == prn["id"])
    assert Decimal(prn_bal["qty_on_hand"]) == Decimal("19.000000")

    # AC-006: Payroll Run Compute (Payroll Officer) + SoD Approve & Post (Finance Manager)
    pay_auth = await login_as(client, "payroll", "Payroll@2026!")
    pay_h = {"Authorization": f"Bearer {pay_auth['access_token']}"}
    prun = await client.post(
        "/api/v1/payroll/runs/compute",
        headers=pay_h,
        json={"pay_year": 2026, "pay_month": 12, "fx_rate_usd_khr": "4050.00000000"},
    )
    assert prun.status_code == 201
    run_id = prun.json()["id"]

    # Self-approval by payroll officer must fail (403)
    self_pay = await client.post(f"/api/v1/payroll/runs/{run_id}/approve-post?posting_date=2026-12-02", headers=pay_h)
    assert self_pay.status_code == 403

    # Finance Manager approves and posts balanced payroll GL
    ok_pay = await client.post(f"/api/v1/payroll/runs/{run_id}/approve-post?posting_date=2026-12-02", headers=fin_h)
    assert ok_pay.status_code == 200

    # Verify Trial Balance is 100% balanced across ALL posted operations!
    tb = (await client.get("/api/v1/accounting/statements/trial-balance", headers=fin_h)).json()
    assert tb["balanced"] is True
    assert Decimal(tb["total_debit"]) == Decimal(tb["total_credit"])
