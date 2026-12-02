import pytest
from httpx import AsyncClient

from app.core.rbac import expand_role_permissions, has_permission, role_requires_mfa
from tests.conftest import login_as


def test_srs_rbac_action_letters_and_mandatory_mfa():
    perms, _ = expand_role_permissions(["FM"])
    assert has_permission(perms, "accounting.journal:V")
    assert has_permission(perms, "accounting.journal:P")
    assert role_requires_mfa(["FINANCE_MANAGER"], perms) is True

    ro_perms, _ = expand_role_permissions(["RO"])
    assert has_permission(ro_perms, "sales.order:V")
    assert not has_permission(ro_perms, "sales.order:P")
    assert role_requires_mfa(["RO"], ro_perms) is False


@pytest.mark.asyncio
async def test_srs_error_envelope_auth_password_history_and_stale_version(client: AsyncClient):
    # TS-003: Identical 401 envelope for unknown user and wrong password
    r_missing = await client.post("/api/v1/auth/login", json={"username_or_email": "no_such_user", "password": "BadPassword@123"})
    r_bad_pw = await client.post("/api/v1/auth/login", json={"username_or_email": "admin", "password": "BadPassword@123"})
    assert r_missing.status_code == 401
    assert r_bad_pw.status_code == 401
    assert r_missing.json()["error"]["code"] == "AUTH_INVALID_CREDENTIALS"
    assert r_missing.json()["error"]["message"] == r_bad_pw.json()["error"]["message"]
    assert "request_id" in r_missing.json()["error"]
    assert r_missing.json()["error"]["message_km"]

    # Login as admin
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    h = {"Authorization": f"Bearer {admin_auth['access_token']}"}
    assert admin_auth["user"]["mfa_enrollment_required"] is True

    # TS-002: Reject < 12 chars and reject password reuse from last-5 history
    short_pw = await client.post(
        "/api/v1/auth/password-change",
        headers=h,
        json={"current_password": "Admin@2026!", "new_password": "Short1!"},
    )
    assert short_pw.status_code == 422

    ok_pw = await client.post(
        "/api/v1/auth/password-change",
        headers=h,
        json={"current_password": "Admin@2026!", "new_password": "NewStrong@2026!"},
    )
    assert ok_pw.status_code == 200

    reuse_pw = await client.post(
        "/api/v1/auth/password-change",
        headers=h,
        json={"current_password": "NewStrong@2026!", "new_password": "NewStrong@2026!"},
    )
    assert reuse_pw.status_code == 422
    assert reuse_pw.json()["error"]["code"] == "PASSWORD_REUSED"

    # Optimistic concurrency (409 STALE_VERSION) + extra="forbid" (422 UNKNOWN_FIELD)
    users = (await client.get("/api/v1/iam/users", headers=h)).json()
    target = next(u for u in users if u["username"] == "cashier")
    bad_extra = await client.patch(
        f"/api/v1/iam/users/{target['id']}",
        headers=h,
        json={"full_name_en": "Bopha Updated", "unexpected_prop": True},
    )
    assert bad_extra.status_code == 422
    assert bad_extra.json()["error"]["code"] == "UNKNOWN_FIELD"

    ok_patch = await client.patch(
        f"/api/v1/iam/users/{target['id']}",
        headers=h,
        json={"full_name_en": "Bopha Updated", "row_version": target["row_version"]},
    )
    assert ok_patch.status_code == 200
    assert ok_patch.json()["row_version"] == target["row_version"] + 1

    stale_patch = await client.patch(
        f"/api/v1/iam/users/{target['id']}",
        headers=h,
        json={"full_name_en": "Stale Overwrite", "row_version": target["row_version"]},
    )
    assert stale_patch.status_code == 409
    assert stale_patch.json()["error"]["code"] == "STALE_VERSION"


@pytest.mark.asyncio
async def test_srs_hash_chained_audit_and_new_module_endpoints(client: AsyncClient):
    admin_auth = await login_as(client, "admin", "Admin@2026!")
    h = {"Authorization": f"Bearer {admin_auth['access_token']}"}

    # TS-010: Audit hash-chain verify
    verify_resp = await client.post("/api/v1/iam/audit-logs/verify", headers=h)
    assert verify_resp.status_code == 200
    v_data = verify_resp.json()
    assert v_data["valid"] is True
    assert v_data["checked_entries"] >= 1

    # Context switch API-IAM-007
    sw = await client.post("/api/v1/auth/switch", headers=h, json={})
    assert sw.status_code == 200
    assert "access_token" in sw.json()

    # Dashboard SRS endpoints
    for ep in ["/api/v1/dashboard/kpis", "/api/v1/dashboard/charts", "/api/v1/dashboard/alerts", "/api/v1/dashboard/drilldown"]:
        r = await client.get(ep, headers=h)
        assert r.status_code == 200, ep

    # 28 Posting Rules + 32 Reports + Separated Module Endpoints
    rules = await client.get("/api/v1/accounting/posting-rules", headers=h)
    assert rules.status_code == 200 and len(rules.json()) == 28

    reports = await client.get("/api/v1/reports", headers=h)
    assert reports.status_code == 200 and len(reports.json()) == 32

    tenants = await client.get("/api/v1/platform/tenants", headers=h)
    assert tenants.status_code == 200 and len(tenants.json()) >= 1

    for ep in [
        "/api/v1/receivables/receipts",
        "/api/v1/receivables/aging",
        "/api/v1/payables/bills",
        "/api/v1/payables/aging",
        "/api/v1/cash/accounts",
        "/api/v1/cash/closings",
        "/api/v1/warehouse/warehouses",
        "/api/v1/warehouse/bins",
        "/api/v1/workflow/instances",
        "/api/v1/assets",
        "/api/v1/master/products",
        "/api/v1/payroll/statutory",
    ]:
        r = await client.get(ep, headers=h)
        assert r.status_code == 200, ep
