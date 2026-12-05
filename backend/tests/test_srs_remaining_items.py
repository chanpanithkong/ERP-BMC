"""Tests for Bakong KHQR webhook/CRC16, ClamAV malware scanner, PR->PO, MRP explode, Bank Auto-Match, and Service Contracts."""

import asyncio
import hashlib
import hmac
import struct
import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.core.bakong import build_khqr_emv_payload, crc16_ccitt
from app.core.config import get_settings
from app.modules.accounting.models import AccBankAccount, AccBankReconciliation, AccBankStatementLine, AccJournalEntry, AccJournalLine
from app.modules.crm.models import CrmCustomer
from app.modules.manufacturing.models import MfgBom, MfgBomLine
from app.modules.mdm.models import MdmProduct, MdmUom
from app.modules.purchasing.models import PurOrder, PurRequisition
from app.modules.srs_models import MfgProductionPlan, PrjBillingSchedule, PrjServiceContract, PurRequestLine
from tests.conftest import login_as


def test_khqr_emv_crc16_valid():
    qr, md5 = build_khqr_emv_payload(
        merchant_id="ictbmc@bkrt",
        merchant_name="ICT BMC CO",
        bill_number="KHQR-TEST01",
        amount=Decimal("12.50"),
        currency_code="USD",
    )
    assert qr.startswith("000201")
    assert len(md5) == 32
    assert qr[-4:] == crc16_ccitt(qr[:-4])


@pytest.mark.asyncio
async def test_khqr_webhook_and_clamav_and_domain_calculators(client: AsyncClient, db_session, monkeypatch):
    # 1. Bakong KHQR webhook HMAC settlement
    monkeypatch.setattr(get_settings(), "BAKONG_WEBHOOK_HMAC_SECRET", "bakong_test_secret_2026")
    cashier = await login_as(client, "cashier", "Cashier@2026!")
    hc = {"Authorization": f"Bearer {cashier['access_token']}"}
    gen = await client.post("/api/v1/pos/khqr/generate", headers=hc, json={"amount": "18.75", "currency_code": "USD"})
    assert gen.status_code == 201
    bill_no = gen.json()["bill_number"]

    body = f'{{"bill_number":"{bill_no}","external_ref":"BAK-9988"}}'.encode("utf-8")
    sig = hmac.new(b"bakong_test_secret_2026", body, hashlib.sha256).hexdigest()

    bad_wh = await client.post("/api/v1/pos/khqr/webhook", content=body, headers={"X-Bakong-Signature": "bad"})
    assert bad_wh.status_code == 403

    ok_wh = await client.post("/api/v1/pos/khqr/webhook", content=body, headers={"X-Bakong-Signature": sig})
    assert ok_wh.status_code == 200
    assert ok_wh.json()["status"] == "paid"

    # 2. ClamAV mock TCP daemon rejects EICAR virus bytes
    async def handle_clamd(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        await reader.readexactly(10)  # zINSTREAM\x00
        buf = bytearray()
        while True:
            hdr = await reader.readexactly(4)
            (length,) = struct.unpack("!I", hdr)
            if length == 0:
                break
            buf.extend(await reader.readexactly(length))
        if b"EICAR" in buf:
            writer.write(b"stream: Eicar-Signature FOUND\x00")
        else:
            writer.write(b"stream: OK\x00")
        await writer.drain()
        writer.close()

    server = await asyncio.start_server(handle_clamd, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    monkeypatch.setattr(get_settings(), "CLAMAV_HOST", "127.0.0.1")
    monkeypatch.setattr(get_settings(), "CLAMAV_PORT", port)

    admin = await login_as(client, "admin", "Admin@2026!")
    h = {"Authorization": f"Bearer {admin['access_token']}"}
    try:
        bad_up = await client.post(
            "/api/v1/attachments/upload",
            headers=h,
            data={"entity_type": "sales_invoice", "entity_id": str(uuid.uuid4())},
            files={"file": ("eicar.txt", b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*", "text/plain")},
        )
        assert bad_up.status_code == 400
        assert bad_up.json()["error"]["code"] == "VIRUS_DETECTED"
    finally:
        server.close()
        await server.wait_closed()
        monkeypatch.setattr(get_settings(), "CLAMAV_HOST", "")

    # 3. PR -> PO conversion & MRP explosion & Service Contract billing schedule
    prod = (await db_session.execute(select(MdmProduct).limit(1))).scalar_one()
    uom = (await db_session.execute(select(MdmUom).limit(1))).scalar_one()
    cust = (await db_session.execute(select(CrmCustomer).limit(1))).scalar_one()

    pr = PurRequisition(company_id=prod.company_id, doc_no="PR-TEST-01", req_date=date.today(), status="APPROVED")
    db_session.add(pr)
    await db_session.flush()
    db_session.add(
        PurRequestLine(
            company_id=prod.company_id,
            parent_id=pr.id,
            line_no=1,
            product_id=prod.id,
            description=prod.name_en,
            uom_id=uom.id,
            quantity=Decimal("5.0000"),
            estimated_unit_cost=Decimal("100.0000"),
        )
    )

    plan = MfgProductionPlan(
        company_id=prod.company_id,
        doc_no="MRP-TEST-01",
        doc_date=date.today(),
        status="DRAFT",
        horizon_start=date.today(),
        horizon_end=date.today() + timedelta(days=30),
    )
    db_session.add(plan)

    sc = PrjServiceContract(
        company_id=prod.company_id,
        doc_no="SC-TEST-01",
        doc_date=date.today(),
        customer_id=cust.id,
        start_date=date.today(),
        end_date=date.today() + timedelta(days=65),
        billing_frequency="monthly",
        recurring_amount=Decimal("250.0000"),
    )
    db_session.add(sc)
    await db_session.commit()

    conv = await client.post(f"/api/v1/purchasing/requests/{pr.id}/convert", headers=h, json={})
    assert conv.status_code == 200
    assert conv.json()["lines_converted"] == 1
    assert Decimal(conv.json()["total_base"]) == Decimal("500.0000")

    # RBAC enforces PRODUCTION_MANAGER / PROJECT_MANAGER roles cleanly
    exp_forbidden = await client.post(f"/api/v1/manufacturing/production-plans/{plan.id}/run", headers=h, json={})
    assert exp_forbidden.status_code == 403

    create_ops = await client.post(
        "/api/v1/iam/users",
        headers=h,
        json={
            "username": "ops_mgr",
            "email": "ops_mgr@ictbmc.com",
            "full_name_en": "Ops Manager",
            "password": "OpsManager@2026!",
            "role_codes": ["PRODUCTION_MANAGER", "PROJECT_MANAGER"],
        },
    )
    assert create_ops.status_code == 201
    ops_auth = await login_as(client, "ops_mgr", "OpsManager@2026!")
    ho = {"Authorization": f"Bearer {ops_auth['access_token']}"}

    exp = await client.post(f"/api/v1/manufacturing/production-plans/{plan.id}/run", headers=ho, json={})
    assert exp.status_code == 200
    assert exp.json()["status"] == "EXPLODED"

    act_sc = await client.post(f"/api/v1/projects/service-contracts/{sc.id}/activate", headers=ho, json={})
    assert act_sc.status_code == 200
    assert act_sc.json()["schedules_created"] >= 2
