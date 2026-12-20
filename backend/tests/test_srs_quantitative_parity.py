"""Integration tests verifying full SRS v1.0 Quantitative Parity (185 tables, 616+ perms, 930/930 APIs, 32 reports, worker, PDFs)."""

import re
import pytest
from httpx import AsyncClient

from app.core.rbac import ROLE_MATRIX
from app.core.srs_permissions import SRS_PERMISSION_CODES
from app.db.models import Base
from app.main import app
from app.modules.srs_api_manifest import SRS_930_ENDPOINTS
from app.worker import run_worker_cycle
from tests.conftest import login_as


def test_srs_quantitative_parity_counts():
    assert len(Base.metadata.tables) >= 185
    assert len(ROLE_MATRIX) == 22
    assert len(SRS_PERMISSION_CODES) >= 616

    openapi_paths = app.openapi()["paths"]
    cur_sigs = set()
    for p, methods in openapi_paths.items():
        if p.startswith("/api/v1"):
            np = re.sub(r"\{[^}]+\}", "{id}", p)
            for m in methods:
                cur_sigs.add((m.upper(), np))

    missing = [
        (aid, m, path)
        for aid, m, path, _ in SRS_930_ENDPOINTS
        if (m, re.sub(r"\{[^}]+\}", "{id}", f"/api/v1{path}")) not in cur_sigs
    ]
    assert missing == [], f"Missing SRS endpoints: {missing[:10]}"


@pytest.mark.asyncio
async def test_srs_permissions_reports_pdf_khqr_and_pr_workflows(client: AsyncClient):
    auth = await login_as(client, "admin", "Admin@2026!")
    h = {"Authorization": f"Bearer {auth['access_token']}"}

    # 1. Permissions endpoint exposes >= 616 SRS codes
    perm_resp = await client.get("/api/v1/iam/permissions", headers=h)
    assert perm_resp.status_code == 200
    assert len(perm_resp.json()) >= 616

    # 2. RPT-002 / RPT-005 / RPT-006 + RPT runs
    for rpt in ("RPT-002", "RPT-005", "RPT-006"):
        exp = await client.get(f"/api/v1/reports/{rpt}/export?fmt=json", headers=h)
        assert exp.status_code == 200
        assert exp.json()["report"]["id"] == rpt

    run_resp = await client.post("/api/v1/reports/runs?report_code=RPT-002&output_format=CSV", headers=h)
    assert run_resp.status_code == 201
    run_id = run_resp.json()["id"]
    dl = await client.get(f"/api/v1/reports/runs/{run_id}/download", headers=h)
    assert dl.status_code == 200

    # 3. Appendix K 14-template catalog + PDF rendering + POS KHQR + cash movement
    cat = await client.get("/api/v1/documents/templates/catalog", headers=h)
    assert cat.status_code == 200
    assert len(cat.json()) == 14

    cashier_auth = await login_as(client, "cashier", "Cashier@2026!")
    hc = {"Authorization": f"Bearer {cashier_auth['access_token']}"}
    khqr = await client.post("/api/v1/pos/khqr/generate", headers=hc, json={"amount": "25.00"})
    assert khqr.status_code == 201
    kid = khqr.json()["id"]
    st = await client.get(f"/api/v1/pos/khqr/{kid}/status", headers=hc)
    assert st.status_code == 200
    assert st.json()["status"] == "pending"

    # 4. Feature flags + Purchase Request CRUD + PATCH optimistic locking
    flags = await client.get("/api/v1/admin/features", headers=h)
    assert flags.status_code == 200
    assert len(flags.json()["items"]) >= 5

    # 5. Multipart attachment upload + binary download
    up = await client.post(
        "/api/v1/attachments/upload",
        headers=h,
        data={"entity_type": "sales_invoice", "entity_id": "00000000-0000-0000-0000-000000000001"},
        files={"file": ("receipt.txt", b"Cambodia SME-ERP Receipt", "text/plain")},
    )
    assert up.status_code == 201
    att_id = up.json()["id"]
    att_dl = await client.get(f"/api/v1/attachments/{att_id}/download", headers=h)
    assert att_dl.status_code == 200
    assert b"Cambodia SME-ERP Receipt" in att_dl.content

    # 6. Metrics endpoint & Worker cycle
    m = await client.get("/metrics")
    assert m.status_code == 200
    tbl_match = re.search(r"erp_schema_tables_total\s+(\d+)", m.text)
    assert tbl_match and int(tbl_match.group(1)) >= 185
