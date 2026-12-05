"""Tests for OIDC SSO, Biometric Attendance Sync, and CamInvoice E-Tax adapters."""

import uuid
from datetime import date
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.modules.crm.models import CrmCustomer
from app.modules.sales.models import SalesInvoice
from tests.conftest import login_as


@pytest.mark.asyncio
async def test_sso_biometric_sync_and_caminvoice_adapters(client: AsyncClient, db_session):
    # 1. OIDC SSO Providers + Callback
    prov = await client.get("/api/v1/auth/sso/providers")
    assert prov.status_code == 200
    assert len(prov.json()["providers"]) >= 1

    sso = await client.post(
        "/api/v1/auth/sso/callback",
        json={"provider": "oidc", "email": "admin@ictbmc.com", "external_subject": "oidc-sub-001"},
    )
    assert sso.status_code == 200
    assert sso.json()["access_token"]
    h = {"Authorization": f"Bearer {sso.json()['access_token']}"}

    # 2. Biometric Attendance Sync (creates log + deduplicates on repeat)
    admin = await login_as(client, "admin", "Admin@2026!")
    ha = {"Authorization": f"Bearer {admin['access_token']}"}
    hm_create = await client.post(
        "/api/v1/iam/users",
        headers=ha,
        json={
            "username": "hr_sync_mgr",
            "email": "hr_sync_mgr@ictbmc.com",
            "full_name_en": "HR Sync Manager",
            "password": "HrManager@2026!",
            "role_codes": ["HR_MANAGER", "SALES_MANAGER"],
        },
    )
    assert hm_create.status_code == 201
    hr_auth = await login_as(client, "hr_sync_mgr", "HrManager@2026!")
    hhr = {"Authorization": f"Bearer {hr_auth['access_token']}"}

    sync1 = await client.post(
        "/api/v1/hr/attendance/biometric-sync",
        headers=hhr,
        json={"punches": [{"emp_code": "EMP-001", "work_date": "2026-12-05", "check_in": "08:05:00", "check_out": "17:10:00"}]},
    )
    assert sync1.status_code == 201
    assert sync1.json()["inserted"] == 1

    sync2 = await client.post(
        "/api/v1/hr/attendance/biometric-sync",
        headers=hhr,
        json={"punches": [{"emp_code": "EMP-001", "work_date": "2026-12-05", "check_in": "08:05:00", "check_out": "17:10:00"}]},
    )
    assert sync2.status_code == 201
    assert sync2.json()["skipped"] == 1

    # 3. CamInvoice E-Tax submission
    cust = (await db_session.execute(select(CrmCustomer).limit(1))).scalar_one()
    inv = SalesInvoice(
        company_id=cust.company_id,
        customer_id=cust.id,
        doc_no=f"INV-CAM-{uuid.uuid4().hex[:6].upper()}",
        invoice_date=date.today(),
        due_date=date.today(),
        currency="USD",
        fx_rate_to_base=Decimal("1.000000"),
        subtotal_txn=Decimal("100.0000"),
        tax_amount_txn=Decimal("10.0000"),
        total_amount_txn=Decimal("110.0000"),
        total_amount_base=Decimal("110.0000"),
        balance_due_txn=Decimal("110.0000"),
        status="POSTED",
    )
    db_session.add(inv)
    await db_session.commit()

    cam = await client.post(f"/api/v1/sales/invoices/{inv.id}/caminvoice-submit", headers=hhr)
    assert cam.status_code == 200
    assert "caminvoice.gov.kh/verify/" in cam.json()["verification_url"]
    assert cam.json()["status"] == "SANDBOX_LOGGED"
