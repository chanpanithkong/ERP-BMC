import uuid
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, Integer
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.db.types import GUID

DEFAULT_TENANT_ID = uuid.UUID("00000000-0000-0000-0000-000000000001")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class UUIDPrimaryKeyMixin:
    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)


class AuditTimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    created_by: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )
    updated_by: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    @property
    def row_version(self) -> int:
        return self.version

    @row_version.setter
    def row_version(self, value: int) -> None:
        self.version = value

    def bump_row_version(self) -> int:
        self.version = (self.version or 1) + 1
        return self.version


class CompanyScopedMixin(UUIDPrimaryKeyMixin, AuditTimestampMixin):
    tenant_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), nullable=True, default=DEFAULT_TENANT_ID, index=True
    )
    company_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    branch_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True, index=True)
