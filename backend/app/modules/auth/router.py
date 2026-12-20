import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Cookie, Depends, Header, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.core.exceptions import account_locked, bad_request, conflict, forbidden, not_found, unauthorized, unprocessable
from app.core.rbac import (
    ROLE_MATRIX,
    CurrentUserContext,
    enforce_permission,
    enforce_row_version,
    expand_role_permissions,
    get_role_spec,
    normalize_role_code,
    role_requires_mfa,
)
from app.core.redis_client import redis_manager
from app.core.security import (
    check_password_not_reused,
    create_access_token,
    decrypt_secret,
    encrypt_secret,
    generate_backup_codes,
    generate_refresh_token,
    generate_totp_secret,
    get_totp_provisioning_uri,
    hash_password,
    hash_token,
    validate_password_complexity,
    verify_password,
    verify_totp_code,
)
from app.db.base import DEFAULT_TENANT_ID
from app.db.session import get_db
from app.modules.admin.service import verify_audit_chain, write_audit_log
from app.modules.auth.models import AuthRefreshSession, AuthRole, AuthUser, AuthUserRole

router = APIRouter(prefix="/auth", tags=["M02 Authentication & RBAC"])
iam_router = APIRouter(prefix="/iam", tags=["M02 IAM & Security (SRS v1.0)"])


class LoginRequest(BaseModel):
    username_or_email: str
    password: str
    totp_code: Optional[str] = None
    company_id: Optional[uuid.UUID] = None


class CreateUserRequest(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    email: EmailStr
    full_name_en: str
    full_name_km: str = ""
    phone: Optional[str] = None
    password: str
    role_codes: list[str]
    assigned_branch_ids: list[uuid.UUID] = []


class MfaVerifyRequest(BaseModel):
    code: str


class PasswordChangeRequest(BaseModel):
    current_password: str
    new_password: str


class PasswordForgotRequest(BaseModel):
    email: EmailStr


class PasswordResetRequest(BaseModel):
    token: str
    new_password: str


class SwitchContextRequest(BaseModel):
    company_id: Optional[uuid.UUID] = None
    branch_id: Optional[uuid.UUID] = None


class UpdateUserRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    full_name_en: Optional[str] = None
    full_name_km: Optional[str] = None
    phone: Optional[str] = None
    is_active: Optional[bool] = None
    role_codes: Optional[list[str]] = None
    assigned_branch_ids: Optional[list[uuid.UUID]] = None
    row_version: Optional[int] = None


class AdminResetPasswordRequest(BaseModel):
    new_password: str


class AssignUserRoleRequest(BaseModel):
    user_id: uuid.UUID
    role_code: Optional[str] = None
    role_id: Optional[uuid.UUID] = None


@router.post("/login")
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    ip = request.client.host if request.client else "unknown"
    ua = request.headers.get("user-agent", "")[:250]

    stmt = select(AuthUser).where(
        (AuthUser.username == payload.username_or_email) | (AuthUser.email == payload.username_or_email),
        AuthUser.deleted_at.is_(None),
    )
    if payload.company_id:
        stmt = stmt.where(AuthUser.company_id == payload.company_id)

    res = await db.execute(stmt)
    user = res.scalar_one_or_none()
    if not user:
        raise unauthorized("Invalid username/email or password")

    now = datetime.now(timezone.utc)
    if user.locked_until and user.locked_until > now:
        raise account_locked("Account locked for 15 minutes after repeated failed attempts (FR-017)")

    if not user.is_active or not verify_password(payload.password, user.password_hash):
        user.failed_attempts += 1
        if user.failed_attempts >= settings.LOGIN_MAX_FAILED_ATTEMPTS:
            user.locked_until = now + timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
        await db.commit()
        await write_audit_log(
            db,
            company_id=user.company_id,
            actor_id=user.id,
            entity_type="auth_users",
            entity_id=user.id,
            action="LOGIN_FAILED",
            ip_address=ip,
            user_agent=ua,
        )
        await db.commit()
        if user.locked_until and user.locked_until > now:
            raise account_locked()
        raise unauthorized("Invalid username/email or password")

    if user.mfa_enabled:
        if not payload.totp_code:
            raise unauthorized("TOTP MFA code required", details={"mfa_required": True})
        secret = decrypt_secret(user.mfa_secret_enc or "")
        if not verify_totp_code(secret, payload.totp_code):
            raise unauthorized("Invalid TOTP MFA code")

    user.failed_attempts = 0
    user.locked_until = None
    user.last_login_at = now

    role_rows = await db.execute(
        select(AuthRole)
        .join(AuthUserRole, AuthUserRole.role_id == AuthRole.id)
        .where(AuthUserRole.user_id == user.id)
    )
    roles = role_rows.scalars().all()
    role_codes = [r.code for r in roles]
    perms, conf = expand_role_permissions(role_codes)

    access_token = create_access_token(
        {"sub": str(user.id), "company_id": str(user.company_id), "roles": role_codes}
    )
    raw_refresh = generate_refresh_token()
    session_rec = AuthRefreshSession(
        company_id=user.company_id,
        user_id=user.id,
        token_hash=hash_token(raw_refresh),
        family_id=uuid.uuid4(),
        ip_address=ip,
        user_agent=ua,
        expires_at=now + timedelta(days=settings.JWT_REFRESH_TTL_DAYS),
    )
    db.add(session_rec)
    await write_audit_log(
        db,
        company_id=user.company_id,
        actor_id=user.id,
        entity_type="auth_users",
        entity_id=user.id,
        action="LOGIN_SUCCESS",
        ip_address=ip,
        user_agent=ua,
    )
    await db.commit()

    is_https = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
    response.set_cookie(
        key="sme_erp_refresh",
        value=raw_refresh,
        httponly=True,
        secure=is_https,
        samesite="lax",
        max_age=settings.JWT_REFRESH_TTL_DAYS * 86400,
    )
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in_sec": settings.JWT_ACCESS_TTL_MIN * 60,
        "user": {
            "id": str(user.id),
            "username": user.username,
            "email": user.email,
            "full_name_en": user.full_name_en,
            "full_name_km": user.full_name_km,
            "company_id": str(user.company_id),
            "assigned_branch_ids": [str(b) for b in (user.assigned_branch_ids or [])],
            "roles": role_codes,
            "permissions": sorted(perms),
            "confidential_scopes": sorted(conf),
            "mfa_enabled": user.mfa_enabled,
            "mfa_enrollment_required": role_requires_mfa(role_codes, perms) and not user.mfa_enabled,
            "tenant_id": str(user.tenant_id or DEFAULT_TENANT_ID),
        },
    }


@router.post("/refresh")
async def refresh_token(
    request: Request,
    response: Response,
    sme_erp_refresh: Optional[str] = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
):
    """FR-014: Rotating refresh token with replay family revocation."""
    if not sme_erp_refresh:
        raise unauthorized("Missing refresh token cookie")

    settings = get_settings()
    token_digest = hash_token(sme_erp_refresh)
    res = await db.execute(select(AuthRefreshSession).where(AuthRefreshSession.token_hash == token_digest))
    sess = res.scalar_one_or_none()
    now = datetime.now(timezone.utc)

    if not sess:
        raise unauthorized("Invalid refresh session")

    if sess.revoked_at is not None:
        # Replay detected: revoke entire family!
        fam_res = await db.execute(
            select(AuthRefreshSession).where(
                AuthRefreshSession.family_id == sess.family_id, AuthRefreshSession.revoked_at.is_(None)
            )
        )
        for s in fam_res.scalars().all():
            s.revoked_at = now
        await db.commit()
        raise unauthorized("Refresh token reuse detected; session family revoked", code="TOKEN_REUSED")

    if sess.expires_at <= now:
        raise unauthorized("Refresh token expired")

    user_res = await db.execute(select(AuthUser).where(AuthUser.id == sess.user_id))
    user = user_res.scalar_one()
    role_rows = await db.execute(
        select(AuthRole)
        .join(AuthUserRole, AuthUserRole.role_id == AuthRole.id)
        .where(AuthUserRole.user_id == user.id)
    )
    role_codes = [r.code for r in role_rows.scalars().all()]

    new_raw = generate_refresh_token()
    new_sess = AuthRefreshSession(
        company_id=user.company_id,
        user_id=user.id,
        token_hash=hash_token(new_raw),
        family_id=sess.family_id,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent", "")[:250],
        expires_at=now + timedelta(days=settings.JWT_REFRESH_TTL_DAYS),
    )
    db.add(new_sess)
    await db.flush()

    sess.revoked_at = now
    sess.replaced_by_session_id = new_sess.id
    await db.commit()

    access_token = create_access_token(
        {"sub": str(user.id), "company_id": str(user.company_id), "roles": role_codes}
    )
    is_https = request.headers.get("x-forwarded-proto", request.url.scheme) == "https"
    response.set_cookie(
        key="sme_erp_refresh",
        value=new_raw,
        httponly=True,
        secure=is_https,
        samesite="lax",
        max_age=settings.JWT_REFRESH_TTL_DAYS * 86400,
    )
    return {"access_token": access_token, "token_type": "bearer"}


@router.post("/logout")
async def logout(
    response: Response,
    sme_erp_refresh: Optional[str] = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
):
    if sme_erp_refresh:
        res = await db.execute(
            select(AuthRefreshSession).where(AuthRefreshSession.token_hash == hash_token(sme_erp_refresh))
        )
        sess = res.scalar_one_or_none()
        if sess and sess.revoked_at is None:
            sess.revoked_at = datetime.now(timezone.utc)
            await db.commit()
    response.delete_cookie("sme_erp_refresh")
    return {"status": "logged_out"}


@router.get("/me")
async def me(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(AuthUser).where(AuthUser.id == ctx.user_id))
    user = res.scalar_one()
    return {
        "id": str(user.id),
        "username": user.username,
        "email": user.email,
        "full_name_en": user.full_name_en,
        "full_name_km": user.full_name_km,
        "company_id": str(ctx.company_id),
        "branch_ids": [str(b) for b in ctx.branch_ids],
        "active_branch_id": str(ctx.active_branch_id) if ctx.active_branch_id else None,
        "roles": ctx.roles,
        "permissions": sorted(ctx.permissions),
        "confidential_scopes": sorted(ctx.confidential_scopes),
        "mfa_enabled": user.mfa_enabled,
    }


@router.post("/mfa/enroll")
async def mfa_enroll(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    res = await db.execute(select(AuthUser).where(AuthUser.id == ctx.user_id))
    user = res.scalar_one()
    secret = generate_totp_secret()
    backups = generate_backup_codes(8)
    user.mfa_secret_enc = encrypt_secret(secret)
    user.mfa_backup_codes_hash = [hash_token(c) for c in backups]
    await db.commit()
    return {
        "provisioning_uri": get_totp_provisioning_uri(secret, user.email),
        "backup_codes": backups,
    }


@router.post("/mfa/verify")
async def mfa_activate(
    payload: MfaVerifyRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    res = await db.execute(select(AuthUser).where(AuthUser.id == ctx.user_id))
    user = res.scalar_one()
    if not user.mfa_secret_enc:
        raise bad_request("MFA enrollment has not been initiated")
    secret = decrypt_secret(user.mfa_secret_enc)
    if not verify_totp_code(secret, payload.code):
        raise bad_request("Invalid TOTP verification code")
    user.mfa_enabled = True
    await db.commit()
    return {"mfa_enabled": True}


@router.get("/sessions")
async def list_my_sessions(
    sme_erp_refresh: Optional[str] = Cookie(default=None),
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """FR-017: List active & recent refresh sessions for the authenticated user."""
    cur_hash = hash_token(sme_erp_refresh) if sme_erp_refresh else None
    res = await db.execute(
        select(AuthRefreshSession)
        .where(AuthRefreshSession.user_id == ctx.user_id)
        .order_by(AuthRefreshSession.created_at.desc())
        .limit(25)
    )
    rows = res.scalars().all()
    return [
        {
            "id": str(s.id),
            "ip_address": s.ip_address or "—",
            "user_agent": s.user_agent or "—",
            "created_at": s.created_at.isoformat(),
            "expires_at": s.expires_at.isoformat(),
            "revoked_at": s.revoked_at.isoformat() if s.revoked_at else None,
            "is_current": bool(cur_hash and s.token_hash == cur_hash),
        }
        for s in rows
    ]


@router.delete("/sessions/{session_id}")
async def revoke_my_session(
    session_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """FR-017: Revoke a specific refresh session belonging to the authenticated user."""
    sess = (
        await db.execute(
            select(AuthRefreshSession).where(
                AuthRefreshSession.id == session_id,
                AuthRefreshSession.user_id == ctx.user_id,
            )
        )
    ).scalar_one_or_none()
    if not sess:
        raise not_found("Session", session_id)
    if sess.revoked_at is None:
        sess.revoked_at = datetime.now(timezone.utc)
        await db.commit()
    return {"id": str(session_id), "status": "revoked"}


@router.get("/login-history")
async def list_my_login_history(
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """FR-017 / FR-019: View recent authentication events for the authenticated user."""
    from app.modules.admin.models import SysAuditLog

    res = await db.execute(
        select(SysAuditLog)
        .where(
            SysAuditLog.company_id == ctx.company_id,
            SysAuditLog.actor_id == ctx.user_id,
            SysAuditLog.action.in_(["LOGIN_SUCCESS", "LOGIN_FAILED", "PASSWORD_CHANGED"]),
        )
        .order_by(SysAuditLog.created_at.desc())
        .limit(25)
    )
    return [
        {
            "id": str(l.id),
            "action": l.action,
            "ip_address": l.ip_address or "—",
            "user_agent": l.user_agent or "—",
            "created_at": l.created_at.isoformat(),
        }
        for l in res.scalars().all()
    ]


async def _get_or_create_role(
    db: AsyncSession, company_id: uuid.UUID, role_code: str, actor_id: uuid.UUID
) -> AuthRole:
    code_up = normalize_role_code(role_code)
    r_res = await db.execute(
        select(AuthRole).where(AuthRole.company_id == company_id, AuthRole.code == code_up)
    )
    role = r_res.scalar_one_or_none()
    spec = get_role_spec(code_up)
    if not role and spec:
        role = AuthRole(
            company_id=company_id,
            code=code_up,
            name_en=code_up.replace("_", " ").title(),
            scope=spec["scope"],
            permissions=sorted(spec["permissions"]),
            confidential_scopes=sorted(spec["confidential"]),
            created_by=actor_id,
            updated_by=actor_id,
        )
        db.add(role)
        await db.flush()
    if not role:
        raise not_found("Role", role_code)
    return role


@router.get("/users")
async def list_users(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "auth.view")
    res = await db.execute(
        select(AuthUser).where(AuthUser.company_id == ctx.company_id, AuthUser.deleted_at.is_(None))
    )
    users = res.scalars().all()
    ur_rows = (
        await db.execute(
            select(AuthUserRole.user_id, AuthRole.code)
            .join(AuthRole, AuthRole.id == AuthUserRole.role_id)
            .where(AuthUserRole.company_id == ctx.company_id)
        )
    ).all()
    roles_by_uid: dict[uuid.UUID, list[str]] = {}
    for uid, rcode in ur_rows:
        roles_by_uid.setdefault(uid, []).append(rcode)
    now = datetime.now(timezone.utc)
    return [
        {
            "id": str(u.id),
            "username": u.username,
            "email": u.email,
            "full_name_en": u.full_name_en,
            "full_name_km": u.full_name_km,
            "phone": u.phone,
            "assigned_branch_ids": u.assigned_branch_ids or [],
            "roles": sorted(roles_by_uid.get(u.id, [])),
            "is_active": u.is_active,
            "is_locked": bool(u.locked_until and u.locked_until > now),
            "locked_until": u.locked_until.isoformat() if u.locked_until else None,
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
            "mfa_enabled": u.mfa_enabled,
            "row_version": u.row_version,
        }
        for u in users
    ]


@router.patch("/users/{user_id}")
async def update_user(
    user_id: uuid.UUID,
    payload: UpdateUserRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "auth.update")
    user = (
        await db.execute(select(AuthUser).where(AuthUser.id == user_id, AuthUser.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not user:
        raise not_found("User", user_id)
    enforce_row_version(user, payload.row_version, "User")
    if payload.full_name_en is not None:
        user.full_name_en = payload.full_name_en
    if payload.full_name_km is not None:
        user.full_name_km = payload.full_name_km
    if payload.phone is not None:
        user.phone = payload.phone
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.assigned_branch_ids is not None:
        user.assigned_branch_ids = [str(b) for b in payload.assigned_branch_ids]
    if payload.role_codes is not None:
        existing_links = (
            await db.execute(select(AuthUserRole).where(AuthUserRole.user_id == user.id))
        ).scalars().all()
        for lnk in existing_links:
            await db.delete(lnk)
        await db.flush()
        for code in payload.role_codes:
            role = await _get_or_create_role(db, ctx.company_id, code, ctx.user_id)
            db.add(AuthUserRole(company_id=ctx.company_id, user_id=user.id, role_id=role.id))
    user.updated_by = ctx.user_id
    user.bump_row_version()
    await write_audit_log(
        db,
        company_id=ctx.company_id,
        actor_id=ctx.user_id,
        entity_type="auth_users",
        entity_id=user.id,
        action="UPDATED",
    )
    await db.commit()
    return {"id": str(user.id), "username": user.username, "is_active": user.is_active, "row_version": user.row_version}


@router.post("/users", status_code=201)
async def create_user(
    payload: CreateUserRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "auth.create")
    if not validate_password_complexity(payload.password):
        raise unprocessable("Password must be >= 12 chars with uppercase, lowercase, digit, and symbol (FR-012)")

    existing = await db.execute(
        select(AuthUser).where(
            AuthUser.company_id == ctx.company_id,
            (AuthUser.username == payload.username) | (AuthUser.email == payload.email),
        )
    )
    if existing.scalar_one_or_none():
        raise conflict("Username or email already exists in this company")

    pw_hash = hash_password(payload.password)
    user = AuthUser(
        company_id=ctx.company_id,
        username=payload.username,
        email=payload.email,
        full_name_en=payload.full_name_en,
        full_name_km=payload.full_name_km,
        phone=payload.phone,
        password_hash=pw_hash,
        password_history=[pw_hash],
        assigned_branch_ids=[str(b) for b in payload.assigned_branch_ids],
        created_by=ctx.user_id,
        updated_by=ctx.user_id,
    )
    db.add(user)
    await db.flush()

    for code in payload.role_codes:
        role = await _get_or_create_role(db, ctx.company_id, code, ctx.user_id)
        db.add(AuthUserRole(company_id=ctx.company_id, user_id=user.id, role_id=role.id))

    await write_audit_log(
        db,
        company_id=ctx.company_id,
        actor_id=ctx.user_id,
        entity_type="auth_users",
        entity_id=user.id,
        action="CREATE",
        before_after={"username": user.username, "roles": payload.role_codes},
    )
    await db.commit()
    return {"id": str(user.id), "username": user.username, "email": user.email}


@router.get("/roles")
async def list_roles(ctx: CurrentUserContext = Depends(get_current_user)):
    enforce_permission(ctx, "auth.view")
    return [
        {
            "code": code,
            "short_code": spec.get("short", code[:2]),
            "scope": spec["scope"],
            "record_scope": spec.get("record_scope", "all"),
            "permissions": sorted(spec["permissions"]),
            "confidential_scopes": sorted(spec["confidential"]),
        }
        for code, spec in ROLE_MATRIX.items()
    ]


@router.post("/switch")
async def switch_company_or_branch(
    payload: SwitchContextRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """SRS API-IAM-007: Switch active company/branch context and issue a scoped access token."""
    target_company = payload.company_id or ctx.company_id
    if not ctx.is_super_admin and target_company != ctx.company_id:
        raise forbidden("Cross-company switch denied")
    if payload.branch_id and not ctx.is_super_admin and ctx.branch_ids and payload.branch_id not in ctx.branch_ids:
        raise forbidden("Branch not assigned to user")

    token = create_access_token(
        {
            "sub": str(ctx.user_id),
            "tenant_id": str(ctx.tenant_id or DEFAULT_TENANT_ID),
            "company_id": str(target_company),
            "bid": str(payload.branch_id or ctx.active_branch_id or ""),
            "roles": ctx.roles,
        }
    )
    return {
        "access_token": token,
        "token_type": "bearer",
        "company_id": str(target_company),
        "branch_id": str(payload.branch_id or ctx.active_branch_id) if (payload.branch_id or ctx.active_branch_id) else None,
    }


@router.post("/mfa-verify")
async def mfa_activate_alias(
    payload: MfaVerifyRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await mfa_activate(payload=payload, ctx=ctx, db=db)


@router.post("/password-change")
async def change_password(
    payload: PasswordChangeRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """SRS M02 / TS-002: Enforce 12+ complexity and last-5 password_history reuse ban."""
    user = (await db.execute(select(AuthUser).where(AuthUser.id == ctx.user_id))).scalar_one()
    if not verify_password(payload.current_password, user.password_hash):
        raise unauthorized("Current password is incorrect")
    if not validate_password_complexity(payload.new_password):
        raise unprocessable("Password must be >= 12 chars with uppercase, lowercase, digit, and symbol")
    if not check_password_not_reused(payload.new_password, user.password_history or [], keep_last=5):
        raise unprocessable("New password cannot match any of the last 5 passwords", code="PASSWORD_REUSED")

    new_hash = hash_password(payload.new_password)
    hist = list(user.password_history or [])
    hist.append(new_hash)
    user.password_hash = new_hash
    user.password_history = hist[-5:]
    user.bump_row_version()
    await write_audit_log(
        db,
        company_id=ctx.company_id,
        actor_id=ctx.user_id,
        entity_type="auth_users",
        entity_id=user.id,
        action="PASSWORD_CHANGED",
    )
    await db.commit()
    return {"status": "password_updated"}


@router.post("/password-forgot")
async def password_forgot(payload: PasswordForgotRequest, request: Request, db: AsyncSession = Depends(get_db)):
    ip = request.client.host if request.client else "unknown"
    allowed, _ = await redis_manager.check_rate_limit(f"pwforgot:{ip}", limit=10, window_sec=300)
    if not allowed:
        from app.core.exceptions import ERPException
        raise ERPException(429, "RATE_LIMITED", "Too many password reset requests; try again later.")
    user = (await db.execute(select(AuthUser).where(AuthUser.email == payload.email, AuthUser.deleted_at.is_(None)))).scalar_one_or_none()
    if user:
        from app.core.mailer import send_email_async
        token = generate_refresh_token()
        cache = await redis_manager.get_client()
        await cache.set(f"pwreset:{hash_token(token)}", str(user.id), ex=900)
        await send_email_async(
            user.email,
            "ICT BMC SME-ERP Password Reset",
            f"Use this reset token within 15 minutes: {token}",
        )
    return {"status": "ok", "message": "If the account exists, a password reset link has been queued."}


@router.post("/password-reset")
async def password_reset(payload: PasswordResetRequest, db: AsyncSession = Depends(get_db)):
    if not validate_password_complexity(payload.new_password):
        raise unprocessable("Password must be >= 12 chars with uppercase, lowercase, digit, and symbol")
    cache = await redis_manager.get_client()
    uid = await cache.get(f"pwreset:{hash_token(payload.token)}")
    if not uid:
        raise bad_request("Invalid or expired password reset token")
    user = (await db.execute(select(AuthUser).where(AuthUser.id == uuid.UUID(uid)))).scalar_one_or_none()
    if not user:
        raise not_found("User")
    if not check_password_not_reused(payload.new_password, user.password_history or [], keep_last=5):
        raise unprocessable("New password cannot match any of the last 5 passwords", code="PASSWORD_REUSED")
    new_hash = hash_password(payload.new_password)
    hist = list(user.password_history or [])
    hist.append(new_hash)
    user.password_hash = new_hash
    user.password_history = hist[-5:]
    user.failed_attempts = 0
    user.locked_until = None
    await cache.delete(f"pwreset:{hash_token(payload.token)}")
    await db.commit()
    return {"status": "password_reset"}


@iam_router.get("/users")
async def iam_list_users(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await list_users(ctx=ctx, db=db)


@iam_router.post("/users", status_code=201)
async def iam_create_user(
    payload: CreateUserRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await create_user(payload=payload, ctx=ctx, db=db)


@iam_router.patch("/users/{user_id}")
async def iam_update_user(
    user_id: uuid.UUID,
    payload: UpdateUserRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await update_user(user_id=user_id, payload=payload, ctx=ctx, db=db)


async def _set_user_state(
    db: AsyncSession,
    ctx: CurrentUserContext,
    user_id: uuid.UUID,
    *,
    is_active: Optional[bool] = None,
    unlock: bool = False,
    action: str,
) -> dict:
    enforce_permission(ctx, "auth.update")
    user = (
        await db.execute(select(AuthUser).where(AuthUser.id == user_id, AuthUser.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not user:
        raise not_found("User", user_id)
    if is_active is not None:
        user.is_active = is_active
    if unlock:
        user.failed_attempts = 0
        user.locked_until = None
    user.updated_by = ctx.user_id
    user.bump_row_version()
    await write_audit_log(
        db, company_id=ctx.company_id, actor_id=ctx.user_id, entity_type="auth_users", entity_id=user.id, action=action
    )
    await db.commit()
    return {"id": str(user.id), "username": user.username, "is_active": user.is_active, "status": action}


@iam_router.post("/users/{user_id}/activate")
async def iam_activate_user(
    user_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    return await _set_user_state(db, ctx, user_id, is_active=True, unlock=True, action="ACTIVATED")


@iam_router.post("/users/{user_id}/deactivate")
async def iam_deactivate_user(
    user_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    return await _set_user_state(db, ctx, user_id, is_active=False, action="DEACTIVATED")


@iam_router.post("/users/{user_id}/unlock")
async def iam_unlock_user(
    user_id: uuid.UUID, ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    return await _set_user_state(db, ctx, user_id, unlock=True, action="UNLOCKED")


@iam_router.post("/users/{user_id}/reset-password")
async def iam_admin_reset_password(
    user_id: uuid.UUID,
    payload: AdminResetPasswordRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "auth.update")
    if not validate_password_complexity(payload.new_password):
        raise unprocessable("Password must be >= 12 chars with uppercase, lowercase, digit, and symbol (FR-012)")
    user = (
        await db.execute(select(AuthUser).where(AuthUser.id == user_id, AuthUser.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not user:
        raise not_found("User", user_id)
    if not check_password_not_reused(payload.new_password, user.password_history or [], keep_last=5):
        raise unprocessable("New password cannot match any of the last 5 passwords", code="PASSWORD_REUSED")
    new_hash = hash_password(payload.new_password)
    hist = list(user.password_history or [])
    hist.append(new_hash)
    user.password_hash = new_hash
    user.password_history = hist[-5:]
    user.failed_attempts = 0
    user.locked_until = None
    user.updated_by = ctx.user_id
    user.bump_row_version()
    await write_audit_log(
        db, company_id=ctx.company_id, actor_id=ctx.user_id, entity_type="auth_users", entity_id=user.id, action="ADMIN_PASSWORD_RESET"
    )
    await db.commit()
    return {"id": str(user.id), "status": "PASSWORD_RESET"}


@iam_router.post("/users/{user_id}/revoke-sessions")
async def iam_revoke_user_sessions(
    user_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "auth.update")
    now = datetime.now(timezone.utc)
    sessions = (
        await db.execute(
            select(AuthRefreshSession).where(
                AuthRefreshSession.company_id == ctx.company_id,
                AuthRefreshSession.user_id == user_id,
                AuthRefreshSession.revoked_at.is_(None),
            )
        )
    ).scalars().all()
    for sess in sessions:
        sess.revoked_at = now
    await write_audit_log(
        db, company_id=ctx.company_id, actor_id=ctx.user_id, entity_type="auth_users", entity_id=user_id, action="SESSIONS_REVOKED"
    )
    await db.commit()
    return {"user_id": str(user_id), "revoked_count": len(sessions), "status": "SESSIONS_REVOKED"}


@iam_router.get("/user-roles")
async def iam_list_user_roles(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "auth.view")
    rows = (
        await db.execute(
            select(AuthUserRole, AuthUser, AuthRole)
            .join(AuthUser, AuthUser.id == AuthUserRole.user_id)
            .join(AuthRole, AuthRole.id == AuthUserRole.role_id)
            .where(AuthUserRole.company_id == ctx.company_id, AuthUser.deleted_at.is_(None))
            .order_by(AuthUser.username.asc(), AuthRole.code.asc())
        )
    ).all()
    return [
        {
            "id": str(ur.id),
            "user_id": str(ur.user_id),
            "username": u.username,
            "full_name_en": u.full_name_en,
            "email": u.email,
            "role_id": str(ur.role_id),
            "role_code": r.code,
            "role_name_en": r.name_en,
            "scope": r.scope,
            "created_at": ur.created_at.isoformat() if ur.created_at else None,
        }
        for ur, u, r in rows
    ]


@iam_router.post("/user-roles", status_code=201)
async def iam_assign_user_role(
    payload: AssignUserRoleRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "auth.update")
    user = (
        await db.execute(select(AuthUser).where(AuthUser.id == payload.user_id, AuthUser.company_id == ctx.company_id))
    ).scalar_one_or_none()
    if not user:
        raise not_found("User", payload.user_id)

    role: Optional[AuthRole] = None
    if payload.role_id:
        role = (
            await db.execute(select(AuthRole).where(AuthRole.id == payload.role_id, AuthRole.company_id == ctx.company_id))
        ).scalar_one_or_none()
    elif payload.role_code:
        role = await _get_or_create_role(db, ctx.company_id, payload.role_code, ctx.user_id)
    if not role:
        raise bad_request("Provide role_code or valid role_id")

    exists = (
        await db.execute(
            select(AuthUserRole).where(AuthUserRole.user_id == user.id, AuthUserRole.role_id == role.id)
        )
    ).scalar_one_or_none()
    if exists:
        raise conflict("User already holds this role")

    link = AuthUserRole(company_id=ctx.company_id, user_id=user.id, role_id=role.id)
    db.add(link)
    await db.flush()
    await write_audit_log(
        db,
        company_id=ctx.company_id,
        actor_id=ctx.user_id,
        entity_type="auth_user_roles",
        entity_id=link.id,
        action="ROLE_ASSIGNED",
        before_after={"username": user.username, "role_code": role.code},
    )
    await db.commit()
    return {
        "id": str(link.id),
        "user_id": str(user.id),
        "username": user.username,
        "role_id": str(role.id),
        "role_code": role.code,
    }


@iam_router.delete("/user-roles/{assignment_id}")
async def iam_remove_user_role(
    assignment_id: uuid.UUID,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "auth.update")
    link = (
        await db.execute(
            select(AuthUserRole).where(AuthUserRole.id == assignment_id, AuthUserRole.company_id == ctx.company_id)
        )
    ).scalar_one_or_none()
    if not link:
        raise not_found("UserRole", assignment_id)
    await write_audit_log(
        db,
        company_id=ctx.company_id,
        actor_id=ctx.user_id,
        entity_type="auth_user_roles",
        entity_id=link.id,
        action="ROLE_REMOVED",
        before_after={"user_id": str(link.user_id), "role_id": str(link.role_id)},
    )
    await db.delete(link)
    await db.commit()
    return {"id": str(assignment_id), "deleted": True}


@iam_router.get("/roles")
async def iam_list_roles(ctx: CurrentUserContext = Depends(get_current_user)):
    return await list_roles(ctx=ctx)


@iam_router.get("/permissions")
async def iam_list_permissions(ctx: CurrentUserContext = Depends(get_current_user)):
    enforce_permission(ctx, "iam.permissions:V")
    from app.core.srs_permissions import SRS_PERMISSIONS
    return [
        {"code": c, "module_code": m, "resource": r, "action": a, "description": d}
        for c, m, r, a, d in SRS_PERMISSIONS
    ]


@iam_router.post("/audit-logs/verify")
async def iam_verify_audit_logs(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "system.audit_logs")
    return await verify_audit_chain(db, ctx.company_id)
