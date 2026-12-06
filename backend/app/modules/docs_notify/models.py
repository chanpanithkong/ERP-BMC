import uuid
from datetime import datetime
from typing import Optional
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CompanyScopedMixin
from app.db.types import GUID, JSONType


class DmsDocument(CompanyScopedMixin, Base):
    __tablename__ = "dms_documents"

    entity_type: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    entity_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    object_key: Mapped[str] = mapped_column(String(255), nullable=False)
    doc_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    retention_locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class NtfNotification(CompanyScopedMixin, Base):
    __tablename__ = "ntf_notifications"

    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(20), nullable=False, default="IN_APP")  # IN_APP, EMAIL, SMS, TELEGRAM
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    link_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class NtfTemplate(CompanyScopedMixin, Base):
    __tablename__ = "notification_templates"

    code: Mapped[str] = mapped_column(String(50), nullable=False)
    channel: Mapped[str] = mapped_column(String(20), nullable=False, default="IN_APP")
    subject_en: Mapped[str] = mapped_column(String(200), nullable=False)
    subject_km: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    body_en: Mapped[str] = mapped_column(Text, nullable=False)
    body_km: Mapped[str] = mapped_column(Text, nullable=False, default="")


class NtfDelivery(CompanyScopedMixin, Base):
    __tablename__ = "notification_deliveries"

    notification_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("ntf_notifications.id"), nullable=False, index=True)
    channel: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="SENT")
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class DmsTemplate(CompanyScopedMixin, Base):
    __tablename__ = "document_templates"

    code: Mapped[str] = mapped_column(String(50), nullable=False)
    name_en: Mapped[str] = mapped_column(String(140), nullable=False)
    name_km: Mapped[str] = mapped_column(String(140), nullable=False, default="")
    html_template: Mapped[str] = mapped_column(Text, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class RptDefinition(CompanyScopedMixin, Base):
    __tablename__ = "report_definitions"

    report_code: Mapped[str] = mapped_column(String(30), nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)
    name_en: Mapped[str] = mapped_column(String(160), nullable=False)
    name_km: Mapped[str] = mapped_column(String(160), nullable=False, default="")


class RptRun(CompanyScopedMixin, Base):
    __tablename__ = "report_runs"

    report_code: Mapped[str] = mapped_column(String(30), nullable=False)
    output_format: Mapped[str] = mapped_column(String(10), nullable=False, default="JSON")
    row_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class DocChatterMessage(CompanyScopedMixin, Base):
    """Per-document interactive Chatter message, mention & attachment feed."""

    __tablename__ = "doc_chatter_messages"

    entity_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    entity_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    author_user_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False)
    author_name: Mapped[str] = mapped_column(String(120), nullable=False)
    message_type: Mapped[str] = mapped_column(String(20), nullable=False, default="NOTE")  # NOTE, MENTION, ATTACHMENT, SYSTEM
    body: Mapped[str] = mapped_column(Text, nullable=False)
    mentioned_user_ids: Mapped[list] = mapped_column(JSONType(), nullable=False, default=list)
    attachment_ids: Mapped[list] = mapped_column(JSONType(), nullable=False, default=list)
