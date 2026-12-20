"""Integration tests for IAM User lifecycle, admin password reset, and User-Role assignments."""

import uuid

import pytest
from httpx import AsyncClient

from tests.conftest import login_as


@pytest.mark.asyncio
async def test_iam_user_and_role_assignment_lifecycle(client: AsyncClient):
    admin = await login_as(client, "admin", "Admin@2026!")
    h = {"Authorization": f"Bearer {admin['access_token']}"}

    suffix = uuid.uuid4().hex[:6]
    uname = f"iamuser_{suffix}"
    create_res = await client.post(
        "/api/v1/iam/users",
        headers=h,
        json={
            "username": uname,
            "email": f"{uname}@ictbmc.com",
            "full_name_en": "IAM Test User",
            "full_name_km": "អ្នកប្រើប្រាស់សាកល្បង",
            "phone": "+85512345678",
            "password": "StrongPass!2026",
            "role_codes": ["SALES_OFFICER"],
            "assigned_branch_ids": [],
        },
    )
    assert create_res.status_code == 201, create_res.text
    uid = create_res.json()["id"]

    # List users includes roles & enriched status flags
    list_res = await client.get("/api/v1/iam/users", headers=h)
    assert list_res.status_code == 200
    created_row = next((u for u in list_res.json() if u["id"] == uid), None)
    assert created_row is not None
    assert "SALES_OFFICER" in created_row["roles"]
    assert created_row["is_active"] is True

    # Assign additional role via /iam/user-roles
    assign_res = await client.post(
        "/api/v1/iam/user-roles",
        headers=h,
        json={"user_id": uid, "role_code": "ACCOUNTANT"},
    )
    assert assign_res.status_code == 201, assign_res.text
    link_id = assign_res.json()["id"]

    # Duplicate role returns 409 conflict
    dup_res = await client.post(
        "/api/v1/iam/user-roles",
        headers=h,
        json={"user_id": uid, "role_code": "ACCOUNTANT"},
    )
    assert dup_res.status_code == 409

    # Remove assigned role
    del_res = await client.delete(f"/api/v1/iam/user-roles/{link_id}", headers=h)
    assert del_res.status_code == 200

    # Deactivate, Activate, Unlock, Admin Reset Password, Revoke Sessions
    r_deact = await client.post(f"/api/v1/iam/users/{uid}/deactivate", headers=h)
    assert r_deact.status_code == 200 and r_deact.json()["is_active"] is False

    r_act = await client.post(f"/api/v1/iam/users/{uid}/activate", headers=h)
    assert r_act.status_code == 200 and r_act.json()["is_active"] is True

    r_pw = await client.post(
        f"/api/v1/iam/users/{uid}/reset-password",
        headers=h,
        json={"new_password": "NewStrong!2027"},
    )
    assert r_pw.status_code == 200

    # New password works to log in
    new_login = await client.post(
        "/api/v1/auth/login",
        json={"username_or_email": uname, "password": "NewStrong!2027"},
    )
    assert new_login.status_code == 200, new_login.text

    r_rev = await client.post(f"/api/v1/iam/users/{uid}/revoke-sessions", headers=h)
    assert r_rev.status_code == 200 and r_rev.json()["revoked_count"] >= 1


@pytest.mark.asyncio
async def test_detail_endpoints_include_nested_child_lines(client: AsyncClient):
    admin = await login_as(client, "admin", "Admin@2026!")
    h = {"Authorization": f"Bearer {admin['access_token']}"}
    je_list = (await client.get("/api/v1/accounting/journals", headers=h)).json()
    if je_list:
        je_id = je_list[0]["id"]
        detail = await client.get(f"/api/v1/accounting/journals/{je_id}", headers=h)
        assert detail.status_code == 200
        assert isinstance(detail.json().get("lines"), list)
        assert len(detail.json()["lines"]) >= 2
