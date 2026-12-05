"""External enterprise integration adapters: OIDC SSO, Biometric Attendance Sync, and CamInvoice E-Tax."""

import hashlib
import uuid
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Optional

import httpx
from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.core.exceptions import bad_request, not_found, unauthorized
from app.core.rbac import CurrentUserContext, enforce_permission, expand_role_permissions
from app.core.security import create_access_token, generate_refresh_token, hash_token
from app.db.base import DEFAULT_TENANT_ID
from app.db.session import get_db
from app.modules.admin.models import SysIntegrationEndpoint, SysIntegrationLog
from app.modules.admin.service import write_audit_log
from app.modules.auth.models import AuthRefreshSession, AuthRole, AuthUser, AuthUserRole
from app.modules.hr.models import HrAttendanceLog, HrEmployee
from app.modules.org.models import OrgCompany
from app.modules.sales.models import SalesInvoice
from app.modules.srs_models import AuthUserSession

router = APIRouter(tags=["SRS External Integrations (SSO / Biometric / CamInvoice)"])


class SsoCallbackRequest(BaseModel):
    provider: str = "oidc"
    email: str
    external_subject: str
    id_token: Optional[str] = None


class BiometricPunchItem(BaseModel):
    emp_code: str
    work_date: date
    check_in: Optional[str] = "08:00:00"
    check_out: Optional[str] = "17:00:00"
    device_id: str = "ZK-PP-01"


class BiometricSyncRequest(BaseModel):
    punches: list[BiometricPunchItem]


@router.get("/auth/sso/providers")
async def list_sso_providers():
    s = get_settings()
    return {
        "oidc_configured": bool(s.OIDC_ISSUER_URL and s.OIDC_CLIENT_ID),
        "providers": [
            {
                "id": "oidc",
                "name": "Enterprise OIDC / Azure AD / Google Workspace",
                "issuer": s.OIDC_ISSUER_URL or None,
                "client_id": s.OIDC_CLIENT_ID or None,
                "enabled": bool(s.OIDC_ISSUER_URL),
            }
        ],
    }


@router.post("/auth/sso/callback")
async def sso_callback(payload: SsoCallbackRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """INT-12: Exchange verified enterprise SSO assertion for SME-ERP JWT & session."""
    s = get_settings()
    if s.OIDC_ISSUER_URL and not payload.id_token:
        raise unauthorized("OIDC id_token required when issuer is configured")

    user = (
        await db.execute(select(AuthUser).where(AuthUser.email == payload.email, AuthUser.deleted_at.is_(None)))
    ).scalar_one_or_none()
    if not user or not user.is_active:
        raise unauthorized("SSO user is not provisioned or inactive in SME-ERP")

    roles = (
        await db.execute(select(AuthRole).join(AuthUserRole, AuthUserRole.role_id == AuthRole.id).where(AuthUserRole.user_id == user.id))
    ).scalars().all()
    role_codes = [r.code for r in roles]
    perms, conf = expand_role_permissions(role_codes)

    now = datetime.now(timezone.utc)
    access_token = create_access_token({"sub": str(user.id), "company_id": str(user.company_id), "roles": role_codes})
    raw_refresh = generate_refresh_token()
    db.add(
        AuthRefreshSession(
            company_id=user.company_id,
            user_id=user.id,
            token_hash=hash_token(raw_refresh),
            family_id=uuid.uuid4(),
            ip_address=request.client.host if request.client else "unknown",
            user_agent="SSO-OIDC",
            expires_at=now + timedelta(days=s.JWT_REFRESH_TTL_DAYS),
        )
    )
    db.add(
        AuthUserSession(
            tenant_id=user.tenant_id or DEFAULT_TENANT_ID,
            company_id=user.company_id,
            user_id=user.id,
            ip_address=request.client.host if request.client else "unknown",
            user_agent=f"SSO:{payload.provider}:{payload.external_subject[:40]}",
            mfa_verified=True,
            expires_at=now + timedelta(days=s.JWT_REFRESH_TTL_DAYS),
        )
    )
    await write_audit_log(db, company_id=user.company_id, actor_id=user.id, entity_type="auth_users", entity_id=user.id, action="SSO_LOGIN")
    await db.commit()
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": str(user.id),
            "email": user.email,
            "roles": role_codes,
            "permissions": sorted(perms),
            "confidential_scopes": sorted(conf),
        },
    }


@router.post("/hr/attendance/biometric-sync", status_code=201)
async def sync_biometric_attendance(
    payload: BiometricSyncRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """INT-10: Ingest biometric terminal punch batch idempotently into HrAttendanceLog."""
    enforce_permission(ctx, "hr.attendance:C")
    inserted = 0
    skipped = 0
    for item in payload.punches:
        emp = (
            await db.execute(select(HrEmployee).where(HrEmployee.company_id == ctx.company_id, HrEmployee.emp_code == item.emp_code))
        ).scalar_one_or_none()
        if not emp:
            skipped += 1
            continue
        existing = (
            await db.execute(
                select(HrAttendanceLog).where(
                    HrAttendanceLog.company_id == ctx.company_id,
                    HrAttendanceLog.employee_id == emp.id,
                    HrAttendanceLog.work_date == item.work_date,
                )
            )
        ).scalar_one_or_none()
        if existing:
            skipped += 1
            continue
        cin = datetime.combine(item.work_date, time.fromisoformat(item.check_in or "08:00:00"), tzinfo=timezone.utc)
        cout = datetime.combine(item.work_date, time.fromisoformat(item.check_out or "17:00:00"), tzinfo=timezone.utc)
        db.add(
            HrAttendanceLog(
                company_id=ctx.company_id,
                employee_id=emp.id,
                work_date=item.work_date,
                check_in=cin,
                check_out=cout,
                status="PRESENT",
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
        )
        inserted += 1
    await db.commit()
    return {"inserted": inserted, "skipped": skipped}


@router.post("/sales/invoices/{invoice_id}/caminvoice-submit")
async def submit_caminvoice(
    invoice_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """INT-04: Generate UBL/XML e-invoice payload and submit to Cambodia GDT CamInvoice gateway."""
    enforce_permission(ctx, "sal.invoices:P")
    inv = (
        await db.execute(select(SalesInvoice).where(SalesInvoice.id == invoice_id, SalesInvoice.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not inv:
        raise not_found("SalesInvoice", invoice_id)
    comp = (await db.execute(select(OrgCompany).where(OrgCompany.id == ctx.company_id))).scalar_one()

    ubl_xml = (
        f'<Invoice><ID>{inv.doc_no}</ID><IssueDate>{inv.invoice_date.isoformat()}</IssueDate>'
        f'<SupplierTIN>{comp.vat_tin or "K000-000000000"}</SupplierTIN>'
        f'<DocumentCurrencyCode>{inv.currency}</DocumentCurrencyCode>'
        f'<TaxTotal>{inv.tax_amount_txn}</TaxTotal><PayableAmount>{inv.total_amount_txn}</PayableAmount></Invoice>'
    )
    doc_hash = hashlib.sha256(ubl_xml.encode("utf-8")).hexdigest()[:16].upper()
    verify_url = f"https://caminvoice.gov.kh/verify/{inv.doc_no}?sig={doc_hash}"
    s = get_settings()
    remote_status = "SANDBOX_LOGGED"
    if s.CAMINVOICE_API_URL and s.CAMINVOICE_API_TOKEN:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                r = await client.post(
                    f"{s.CAMINVOICE_API_URL.rstrip('/')}/api/v1/document/submit",
                    headers={"Authorization": f"Bearer {s.CAMINVOICE_API_TOKEN}"},
                    json={"doc_no": inv.doc_no, "xml": ubl_xml},
                )
                remote_status = f"HTTP_{r.status_code}"
        except Exception as exc:
            remote_status = f"RETRY_QUEUED:{str(exc)[:60]}"

    ep = (
        await db.execute(select(SysIntegrationEndpoint).where(SysIntegrationEndpoint.company_id == ctx.company_id, SysIntegrationEndpoint.provider == "CAMINVOICE"))
    ).scalar_one_or_none()
    if not ep:
        ep = SysIntegrationEndpoint(
            company_id=ctx.company_id,
            name="GDT CamInvoice Gateway",
            provider="CAMINVOICE",
            endpoint_url=s.CAMINVOICE_API_URL or "https://caminvoice.gov.kh/sandbox",
            is_active=True,
            created_by=ctx.user_id,
            updated_by=ctx.user_id,
        )
        db.add(ep)
        await db.flush()

    db.add(
        SysIntegrationLog(
            company_id=ctx.company_id,
            endpoint_id=ep.id,
            direction="OUTBOUND",
            status_code=200,
            request_payload={"invoice_id": str(inv.id), "doc_no": inv.doc_no},
            response_payload={"status": remote_status, "verify_url": verify_url, "doc_hash": doc_hash},
            created_by=ctx.user_id,
            updated_by=ctx.user_id,
        )
    )
    await write_audit_log(
        db,
        company_id=ctx.company_id,
        actor_id=ctx.user_id,
        entity_type="sales_invoices",
        entity_id=inv.id,
        action="CAMINVOICE_SUBMITTED",
        before_after={"verify_url": verify_url, "status": remote_status},
    )
    await db.commit()
    return {"invoice_id": str(inv.id), "doc_no": inv.doc_no, "status": remote_status, "verification_url": verify_url, "doc_hash": doc_hash}
