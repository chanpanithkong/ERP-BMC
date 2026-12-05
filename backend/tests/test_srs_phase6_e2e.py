import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.crm.models import CrmCustomer
from app.modules.hr.models import HrEmployee
from tests.conftest import login_as


@pytest.mark.asyncio
async def test_phase6_all_32_reports_and_bilingual_document_exports(
    client: AsyncClient, db_session: AsyncSession
):
    fin_auth = await login_as(client, "finance", "Finance@2026!")
    h = {"Authorization": f"Bearer {fin_auth['access_token']}"}
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    admin_h = {"Authorization": f"Bearer {admin_auth['access_token']}"}

    # Ensure payroll user can compute and list payslips
    pay_user = await client.post(
        "/api/v1/auth/users",
        headers=admin_h,
        json={
            "username": "e2e_hr_p6",
            "email": "e2ehr@ictbmc.com",
            "full_name_en": "HR Ops",
            "password": "StrongUser@2026!",
            "role_codes": ["PROJECT_MANAGER", "ACCOUNTANT", "PRODUCTION_MANAGER"],
        },
    )
    assert pay_user.status_code == 201, pay_user.text

    # 1. Create & post a Sales Invoice from Project Billing -> export Tax Invoice PDF
    cust = (await db_session.execute(select(CrmCustomer).limit(1))).scalar_one()
    emp = (await db_session.execute(select(HrEmployee).limit(1))).scalar_one()
    ops_h = {"Authorization": f"Bearer {(await login_as(client, 'e2e_hr_p6', 'StrongUser@2026!'))['access_token']}"}

    prj = (
        await client.post(
            "/api/v1/projects",
            headers=ops_h,
            json={"name_en": "Phase 6 E2E Project", "customer_id": str(cust.id), "budget_base": "1000.0000", "start_date": "2026-12-01"},
        )
    ).json()
    ts = await client.post(
        "/api/v1/projects/timesheets",
        headers=ops_h,
        json={"project_id": prj["id"], "employee_id": str(emp.id), "work_date": "2026-12-02", "hours": "4.00", "hourly_bill_rate_base": "50.0000", "is_billable": True},
    )
    assert ts.status_code == 201, ts.text
    bill = (await client.post(f"/api/v1/projects/{prj['id']}/bill", headers=ops_h)).json()
    inv_id = bill["invoice_id"]

    inv_pdf = await client.get(f"/api/v1/documents/tax-invoice/{inv_id}/pdf", headers=h)
    assert inv_pdf.status_code == 200 and len(inv_pdf.content) > 50

    # 2. Compute Payroll Run -> list payslips -> export Bilingual Payslip PDF
    pay_clerk = await client.post(
        "/api/v1/auth/users",
        headers=admin_h,
        json={
            "username": "pay_tester_p6",
            "email": "paytest6@ictbmc.com",
            "full_name_en": "Payroll Tester",
            "password": "StrongUser@2026!",
            "role_codes": ["PAYROLL_OFFICER"],
        },
    )
    assert pay_clerk.status_code == 201, pay_clerk.text
    pay_h = {"Authorization": f"Bearer {(await login_as(client, 'pay_tester_p6', 'StrongUser@2026!'))['access_token']}"}

    run_resp = await client.post(
        "/api/v1/payroll/runs/compute",
        headers=pay_h,
        json={"pay_year": 2026, "pay_month": 12, "fx_rate_usd_khr": "4050.00000000"},
    )
    assert run_resp.status_code == 201, run_resp.text
    run_id = run_resp.json()["id"]

    slips_resp = await client.get(f"/api/v1/payroll/payslips?run_id={run_id}", headers=pay_h)
    assert slips_resp.status_code == 200, slips_resp.text
    slips = slips_resp.json()
    assert len(slips) >= 1 and "net_pay_base" in slips[0]

    slip_pdf = await client.get(f"/api/v1/documents/payslip/{slips[0]['id']}/pdf", headers=pay_h)
    assert slip_pdf.status_code == 200 and len(slip_pdf.content) > 50

    # 3. Verify all 32 SRS reports (RPT-001..RPT-032) across JSON, CSV, and XLSX
    catalog = (await client.get("/api/v1/reports", headers=h)).json()
    assert len(catalog) == 32
    for item in catalog:
        rid = item["id"]
        for fmt in ("json", "csv", "xlsx"):
            r = await client.get(f"/api/v1/reports/{rid}/export?fmt={fmt}", headers=h)
            assert r.status_code == 200, f"{rid} ({fmt}) failed: {r.text}"
            assert len(r.content) > 0, f"{rid} ({fmt}) returned empty body"
    for rid in ("RPT-001", "RPT-016", "RPT-018"):
        r_pdf = await client.get(f"/api/v1/reports/{rid}/export?fmt=pdf", headers=h)
        assert r_pdf.status_code == 200 and len(r_pdf.content) > 50
