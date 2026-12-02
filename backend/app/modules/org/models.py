import uuid
from datetime import date, datetime
from typing import Optional
from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import AuditTimestampMixin, Base, CompanyScopedMixin, DEFAULT_TENANT_ID, UUIDPrimaryKeyMixin
from app.db.types import GUID, JSONType


class OrgTenant(UUIDPrimaryKeyMixin, AuditTimestampMixin, Base):
    """SRS DD-01 / M24: Global tenant registry for row-level multi-tenancy."""

    __tablename__ = "tenants"
    __table_args__ = (UniqueConstraint("code", name="uq_tenant_code"),)

    code: Mapped[str] = mapped_column(String(30), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    plan_code: Mapped[str] = mapped_column(String(40), nullable=False, default="ENTERPRISE")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="ACTIVE")
    max_companies: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    max_users: Mapped[int] = mapped_column(Integer, nullable=False, default=500)


class OrgCompany(UUIDPrimaryKeyMixin, AuditTimestampMixin, Base):
    __tablename__ = "org_companies"
    __table_args__ = (
        CheckConstraint("base_currency IN ('USD', 'KHR', 'THB', 'SGD', 'EUR')", name="ck_company_base_currency"),
        UniqueConstraint("code", name="uq_org_company_code"),
    )

    tenant_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True, index=True)
    code: Mapped[str] = mapped_column(String(25), nullable=False)
    legal_name_en: Mapped[str] = mapped_column(String(160), nullable=False)
    legal_name_km: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    vat_tin: Mapped[Optional[str]] = mapped_column(String(40), nullable=True, index=True)
    registration_no: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    base_currency: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    base_currency_locked: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    fiscal_year_start_month: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    address_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    address_km: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    logo_object_key: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    allow_negative_stock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class OrgBranch(CompanyScopedMixin, Base):
    __tablename__ = "org_branches"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_org_branch_code"),)

    code: Mapped[str] = mapped_column(String(25), nullable=False)
    name_en: Mapped[str] = mapped_column(String(160), nullable=False)
    name_km: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    address_en: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    address_km: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    default_warehouse_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class OrgDepartment(CompanyScopedMixin, Base):
    __tablename__ = "org_departments"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_org_dept_code"),)

    parent_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("org_departments.id"), nullable=True)
    code: Mapped[str] = mapped_column(String(25), nullable=False)
    name_en: Mapped[str] = mapped_column(String(160), nullable=False)
    name_km: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class OrgCostCenter(CompanyScopedMixin, Base):
    __tablename__ = "org_cost_centers"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_org_cc_code"),)

    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("org_departments.id"), nullable=True)
    code: Mapped[str] = mapped_column(String(25), nullable=False)
    name_en: Mapped[str] = mapped_column(String(160), nullable=False)
    name_km: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
