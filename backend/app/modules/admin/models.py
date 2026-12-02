import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import AuditTimestampMixin, Base, CompanyScopedMixin, DEFAULT_TENANT_ID, UUIDPrimaryKeyMixin
from app.db.types import GUID, JSONType


class SysSetting(CompanyScopedMixin, Base):
    __tablename__ = "sys_settings"
    __table_args__ = (UniqueConstraint("company_id", "setting_key", name="uq_sys_setting_key"),)

    setting_key: Mapped[str] = mapped_column(String(80), nullable=False)
    setting_value: Mapped[dict] = mapped_column(JSONType(), nullable=False, default=dict)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")


class SysSequence(CompanyScopedMixin, Base):
    __tablename__ = "sys_sequences"
    __table_args__ = (UniqueConstraint("company_id", "doc_type", "seq_year", name="uq_sys_seq_doc_year"),)

    doc_type: Mapped[str] = mapped_column(String(30), nullable=False)
    prefix: Mapped[str] = mapped_column(String(15), nullable=False)
    seq_year: Mapped[int] = mapped_column(Integer, nullable=False)
    current_value: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    padding: Mapped[int] = mapped_column(Integer, nullable=False, default=5)


class SysAuditLog(UUIDPrimaryKeyMixin, Base):
    """BR-025 / FR-023 / TS-010: Append-only immutable & SHA-256 hash-chained audit trail."""

    __tablename__ = "sys_audit_logs"

    tenant_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True, default=DEFAULT_TENANT_ID, index=True)
    company_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True, index=True)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True, index=True)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entity_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    before_after: Mapped[Optional[dict]] = mapped_column(JSONType(), nullable=True)
    prev_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    row_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SysIdempotencyKey(UUIDPrimaryKeyMixin, AuditTimestampMixin, Base):
    __tablename__ = "sys_idempotency_keys"
    __table_args__ = (UniqueConstraint("company_id", "idempotency_key", "endpoint", name="uq_sys_idempotency"),)

    company_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False)
    endpoint: Mapped[str] = mapped_column(String(160), nullable=False)
    request_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    response_status: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body: Mapped[dict] = mapped_column(JSONType(), nullable=False, default=dict)


class SysBackgroundJob(CompanyScopedMixin, Base):
    """SRS M24: Background queue job tracker."""

    __tablename__ = "background_jobs"

    job_type: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="QUEUED")
    payload: Mapped[dict] = mapped_column(JSONType(), nullable=False, default=dict)
    result: Mapped[Optional[dict]] = mapped_column(JSONType(), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class SysImportJob(CompanyScopedMixin, Base):
    """SRS M24: Data import batch tracker."""

    __tablename__ = "import_jobs"

    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    file_name: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING")
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    success_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_rows: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class SysImportError(CompanyScopedMixin, Base):
    __tablename__ = "import_errors"

    import_job_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("import_jobs.id"), nullable=False, index=True)
    row_number: Mapped[int] = mapped_column(Integer, nullable=False)
    error_code: Mapped[str] = mapped_column(String(40), nullable=False)
    error_message: Mapped[str] = mapped_column(Text, nullable=False)
    raw_row: Mapped[Optional[dict]] = mapped_column(JSONType(), nullable=True)


class SysBackupRun(CompanyScopedMixin, Base):
    __tablename__ = "backup_runs"

    storage_uri: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="COMPLETED")
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    checksum_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class SysIntegrationEndpoint(CompanyScopedMixin, Base):
    __tablename__ = "integration_endpoints"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)  # BAKONG_KHQR, SMTP, TELEGRAM, WEBHOOK
    endpoint_url: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    config: Mapped[dict] = mapped_column(JSONType(), nullable=False, default=dict)


class SysIntegrationLog(CompanyScopedMixin, Base):
    __tablename__ = "integration_logs"

    endpoint_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("integration_endpoints.id"), nullable=False, index=True)
    direction: Mapped[str] = mapped_column(String(10), nullable=False, default="OUTBOUND")
    status_code: Mapped[int] = mapped_column(Integer, nullable=False, default=200)
    request_payload: Mapped[Optional[dict]] = mapped_column(JSONType(), nullable=True)
    response_payload: Mapped[Optional[dict]] = mapped_column(JSONType(), nullable=True)
