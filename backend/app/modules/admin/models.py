import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import Boolean, DateTime, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import AuditTimestampMixin, Base, CompanyScopedMixin, UUIDPrimaryKeyMixin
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

    doc_type: Mapped[str] = mapped_column(String(30), nullable=False)  # QT, SO, DO, INV, CN, PR, PO, GRN, BILL, DN, PAY, PV, JE, TRF, ADJ, EXP, PAYR, POS
    prefix: Mapped[str] = mapped_column(String(15), nullable=False)
    seq_year: Mapped[int] = mapped_column(Integer, nullable=False)
    current_value: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    padding: Mapped[int] = mapped_column(Integer, nullable=False, default=5)


class SysAuditLog(UUIDPrimaryKeyMixin, Base):
    """BR-025 / FR-023: Append-only immutable security & transaction audit trail."""

    __tablename__ = "sys_audit_logs"

    company_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True, index=True)
    actor_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True, index=True)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entity_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    before_after: Mapped[Optional[dict]] = mapped_column(JSONType(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class SysIdempotencyKey(UUIDPrimaryKeyMixin, AuditTimestampMixin, Base):
    __tablename__ = "sys_idempotency_keys"
    __table_args__ = (UniqueConstraint("company_id", "idempotency_key", "endpoint", name="uq_sys_idempotency"),)

    company_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(120), nullable=False)
    endpoint: Mapped[str] = mapped_column(String(160), nullable=False)
    response_status: Mapped[int] = mapped_column(Integer, nullable=False)
    response_body: Mapped[dict] = mapped_column(JSONType(), nullable=False, default=dict)
