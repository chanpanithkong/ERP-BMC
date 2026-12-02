import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import AuditTimestampMixin, Base, CompanyScopedMixin, UUIDPrimaryKeyMixin
from app.db.types import GUID, JSONType


class AuthUser(CompanyScopedMixin, Base):
    __tablename__ = "auth_users"
    __table_args__ = (
        UniqueConstraint("company_id", "username", name="uq_auth_user_username"),
        UniqueConstraint("company_id", "email", name="uq_auth_user_email"),
    )

    username: Mapped[str] = mapped_column(String(80), nullable=False)
    email: Mapped[str] = mapped_column(String(150), nullable=False)
    full_name_en: Mapped[str] = mapped_column(String(160), nullable=False)
    full_name_km: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    password_history: Mapped[list] = mapped_column(JSONType(), nullable=False, default=list)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    mfa_secret_enc: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    mfa_backup_codes_hash: Mapped[list] = mapped_column(JSONType(), nullable=False, default=list)
    failed_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    assigned_branch_ids: Mapped[list] = mapped_column(JSONType(), nullable=False, default=list)
    is_super_admin: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AuthRole(CompanyScopedMixin, Base):
    __tablename__ = "auth_roles"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_auth_role_code"),)

    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    name_km: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    scope: Mapped[str] = mapped_column(String(20), nullable=False, default="COMPANY")
    permissions: Mapped[list] = mapped_column(JSONType(), nullable=False, default=list)
    confidential_scopes: Mapped[list] = mapped_column(JSONType(), nullable=False, default=list)


class AuthUserRole(UUIDPrimaryKeyMixin, AuditTimestampMixin, Base):
    __tablename__ = "auth_user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role_id", name="uq_auth_user_role"),)

    company_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("auth_users.id"), nullable=False, index=True)
    role_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("auth_roles.id"), nullable=False, index=True)


class AuthRefreshSession(UUIDPrimaryKeyMixin, AuditTimestampMixin, Base):
    __tablename__ = "auth_refresh_sessions"

    company_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("auth_users.id"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    family_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    replaced_by_session_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
