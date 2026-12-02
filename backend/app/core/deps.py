import uuid
from typing import Optional

import jwt
from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import forbidden, unauthorized
from app.core.rbac import ROLE_MATRIX, CurrentUserContext, expand_role_permissions, normalize_role_code
from app.core.security import decode_access_token
from app.db.base import DEFAULT_TENANT_ID
from app.db.session import get_db, set_rls_context
from app.modules.auth.models import AuthRole, AuthUser, AuthUserRole
from app.modules.org.models import OrgCompany

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    x_company_id: Optional[str] = Header(default=None, alias="X-Company-ID"),
    x_branch_id: Optional[str] = Header(default=None, alias="X-Branch-ID"),
    db: AsyncSession = Depends(get_db),
) -> CurrentUserContext:
    if not credentials or not credentials.credentials:
        raise unauthorized("Missing Bearer access token")

    try:
        payload = decode_access_token(credentials.credentials)
    except jwt.ExpiredSignatureError:
        raise unauthorized("Access token expired")
    except jwt.InvalidTokenError:
        raise unauthorized("Invalid access token")

    user_id = uuid.UUID(payload["sub"])
    res = await db.execute(select(AuthUser).where(AuthUser.id == user_id, AuthUser.deleted_at.is_(None)))
    user = res.scalar_one_or_none()
    if not user or not user.is_active:
        raise unauthorized("User account is inactive or missing")

    role_rows = await db.execute(
        select(AuthRole)
        .join(AuthUserRole, AuthUserRole.role_id == AuthRole.id)
        .where(AuthUserRole.user_id == user.id)
    )
    roles = role_rows.scalars().all()
    role_codes = [r.code for r in roles]
    perms, conf = expand_role_permissions(role_codes)
    for r in roles:
        perms.update(r.permissions or [])
        conf.update(r.confidential_scopes or [])

    requested_company_id = uuid.UUID(x_company_id) if x_company_id else user.company_id
    if not user.is_super_admin and requested_company_id != user.company_id:
        raise forbidden("Cross-company access denied (BR-001)")

    comp_res = await db.execute(select(OrgCompany.tenant_id).where(OrgCompany.id == requested_company_id))
    comp_tenant = comp_res.scalar_one_or_none()
    tenant_id = user.tenant_id or comp_tenant or DEFAULT_TENANT_ID

    assigned_branches = [uuid.UUID(str(b)) for b in (user.assigned_branch_ids or [])]
    active_branch = uuid.UUID(x_branch_id) if x_branch_id else (assigned_branches[0] if assigned_branches else None)
    if active_branch and not user.is_super_admin and assigned_branches and active_branch not in assigned_branches:
        raise forbidden("Cross-branch access denied (BR-001)")

    scopes = [ROLE_MATRIX.get(normalize_role_code(rc), {}).get("record_scope", "all") for rc in role_codes]
    record_scope = "all" if "all" in scopes else ("team" if "team" in scopes else "own")

    await set_rls_context(
        db,
        tenant_id=tenant_id,
        company_id=requested_company_id,
        branch_id=active_branch,
    )

    return CurrentUserContext(
        user_id=user.id,
        username=user.username,
        email=user.email,
        company_id=requested_company_id,
        branch_ids=assigned_branches,
        active_branch_id=active_branch,
        roles=role_codes,
        permissions=perms,
        confidential_scopes=conf,
        is_super_admin=user.is_super_admin,
        tenant_id=tenant_id,
        record_scope=record_scope,
        mfa_enabled=user.mfa_enabled,
    )
