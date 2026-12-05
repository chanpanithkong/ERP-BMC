import pytest
from httpx import AsyncClient

from tests.conftest import login_as


@pytest.mark.asyncio
async def test_phase9_platform_tenants_org_setup_bank_recon_and_asset_maintenance(client: AsyncClient):
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    fin_auth = await login_as(client, "finance", "Finance@2026!")
    h = {"Authorization": f"Bearer {admin_auth['access_token']}"}
    fin_h = {"Authorization": f"Bearer {fin_auth['access_token']}"}

    # 1. Multi-Tenant Provisioning (/platform/tenants)
    t_resp = await client.post(
        "/api/v1/platform/tenants",
        headers=h,
        json={"code": "MEKONG-9", "name": "Mekong Holdings Ltd", "plan_code": "ENTERPRISE", "max_companies": 5, "max_users": 100},
    )
    assert t_resp.status_code == 201, t_resp.text
    tenants = (await client.get("/api/v1/platform/tenants", headers=h)).json()
    assert any(t["code"] == "MEKONG-9" for t in tenants)

    # 2. Org Branches, Cost Centers & Fiscal Period Generation (/org/*)
    br = await client.post("/api/v1/org/branches", headers=h, json={"code": "KPC-BR", "name_en": "Kampong Cham Branch"})
    assert br.status_code == 201, br.text
    assert any(b["code"] == "KPC-BR" for b in (await client.get("/api/v1/org/branches", headers=h)).json())

    cc = await client.post("/api/v1/org/cost-centers", headers=h, json={"code": "CC-P9", "name_en": "Phase 9 Ops CC"})
    assert cc.status_code == 201, cc.text
    assert any(c["code"] == "CC-P9" for c in (await client.get("/api/v1/org/cost-centers", headers=h)).json())

    fy = await client.post("/api/v1/org/periods/generate", headers=fin_h, json={"fiscal_year": 2027})
    assert fy.status_code == 201, fy.text
    assert any(p["period_code"] == "2027-01" for p in (await client.get("/api/v1/org/periods", headers=h)).json())

    # 3. Cash Bank Statement Reconciliation -> Finalize (/accounting/bank-reconciliations)
    banks = (await client.get("/api/v1/cash/accounts", headers=fin_h)).json()
    recon = await client.post(
        "/api/v1/accounting/bank-reconciliations",
        headers=fin_h,
        json={"bank_account_id": banks[0]["id"], "statement_date": "2026-12-05", "statement_ending_balance": "1000.0000"},
    )
    assert recon.status_code == 201, recon.text
    recon_fin = await client.post(f"/api/v1/accounting/bank-reconciliations/{recon.json()['id']}/finalize", headers=fin_h)
    assert recon_fin.status_code == 200 and recon_fin.json()["status"] == "FINALIZED"

    # 4. Fixed Asset Register -> Maintenance Log -> Depreciation Schedule (/assets/*)
    asset = await client.post(
        "/api/v1/fixed-assets",
        headers=fin_h,
        json={"name_en": "Generator P9", "acquisition_date": "2026-12-01", "acquisition_cost_base": "2400.0000", "useful_life_months": 24},
    )
    assert asset.status_code == 201, asset.text
    asset_id = asset.json()["id"]

    maint = await client.post(
        f"/api/v1/assets/{asset_id}/maintenance",
        headers=fin_h,
        json={"maintenance_date": "2026-12-05", "description": "Oil & Filter Service", "cost_base": "45.0000"},
    )
    assert maint.status_code == 201, maint.text
    maints = (await client.get("/api/v1/assets/maintenance", headers=fin_h)).json()
    assert any(m["asset_id"] == asset_id for m in maints)

    depr = await client.post("/api/v1/fixed-assets/depreciation/run?posting_date=2026-12-31", headers=fin_h)
    assert depr.status_code == 200, depr.text
    scheds = (await client.get("/api/v1/assets/depreciation-schedules", headers=fin_h)).json()
    assert len(scheds) >= 1
