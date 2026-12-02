import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Cookie, Depends, Request, Response
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.deps import get_current_user
from app.core.exceptions import account_locked, bad_request, conflict, not_found, unauthorized
from app.core.rbac import ROLE_MATRIX, CurrentUserContext, enforce_permission, expand_role_permissions
from app.core.redis_client import redis_manager
from app.core.security import (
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
from app.db.session import get_db
from app.modules.admin.service import write_audit_log
from app.modules.auth.models import AuthRefreshSession, AuthRole, AuthUser, AuthUserRole

router = APIRouter(prefix="/auth", tags=["M02 Authentication & RBAC"])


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

    response.set_cookie(
        key="sme_erp_refresh",
        value=raw_refresh,
        httponly=True,
        secure=settings.APP_ENV == "production",
        samesite="strict",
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
        raise unauthorized("Refresh token reuse detected; session family revoked")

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
    response.set_cookie(
        key="sme_erp_refresh",
        value=new_raw,
        httponly=True,
        secure=settings.APP_ENV == "production",
        samesite="strict",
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


@router.get("/users")
async def list_users(ctx: CurrentUserContext = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    enforce_permission(ctx, "auth.view")
    res = await db.execute(
        select(AuthUser).where(AuthUser.company_id == ctx.company_id, AuthUser.deleted_at.is_(None))
    )
    users = res.scalars().all()
    return [
        {
            "id": str(u.id),
            "username": u.username,
            "email": u.email,
            "full_name_en": u.full_name_en,
            "full_name_km": u.full_name_km,
            "is_active": u.is_active,
            "mfa_enabled": u.mfa_enabled,
        }
        for u in users
    ]


@router.post("/users", status_code=201)
async def create_user(
    payload: CreateUserRequest,
    ctx: CurrentUserContext = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    enforce_permission(ctx, "auth.create")
    if not validate_password_complexity(payload.password):
        raise bad_request("Password must be >= 10 chars with uppercase, lowercase, digit, and symbol (FR-013)")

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
        r_res = await db.execute(
            select(AuthRole).where(AuthRole.company_id == ctx.company_id, AuthRole.code == code.upper())
        )
        role = r_res.scalar_one_or_none()
        if not role and code.upper() in ROLE_MATRIX:
            spec = ROLE_MATRIX[code.upper()]
            role = AuthRole(
                company_id=ctx.company_id,
                code=code.upper(),
                name_en=code.replace("_", " ").title(),
                scope=spec["scope"],
                permissions=sorted(spec["permissions"]),
                confidential_scopes=sorted(spec["confidential"]),
                created_by=ctx.user_id,
                updated_by=ctx.user_id,
            )
            db.add(role)
            await db.flush()
        if not role:
            raise not_found("Role", code)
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
            "scope": spec["scope"],
            "permissions": sorted(spec["permissions"]),
            "confidential_scopes": sorted(spec["confidential"]),
        }
        for code, spec in ROLE_MATRIX.items()
    ]
