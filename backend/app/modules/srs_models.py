"""Additional 48 SRS v1.0 Database Tables (Section 10.2) completing the 185-table schema."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import AuditTimestampMixin, Base, CompanyScopedMixin, DEFAULT_TENANT_ID, UUIDPrimaryKeyMixin
from app.db.types import GUID, JSONType


# ---------------------------------------------------------------------------
# M02 User & Access Management (6 tables)
# ---------------------------------------------------------------------------


class AuthPermission(UUIDPrimaryKeyMixin, AuditTimestampMixin, Base):
    __tablename__ = "permissions"
    __table_args__ = (UniqueConstraint("code", name="uq_srs_permission_code"),)

    code: Mapped[str] = mapped_column(String(80), nullable=False)
    module_code: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    resource: Mapped[str] = mapped_column(String(40), nullable=False)
    action: Mapped[str] = mapped_column(String(1), nullable=False)
    description: Mapped[str] = mapped_column(String(200), nullable=False, default="")


class AuthRolePermission(CompanyScopedMixin, Base):
    __tablename__ = "role_permissions"
    __table_args__ = (UniqueConstraint("role_id", "permission_id", name="uq_srs_role_perm"),)

    role_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("auth_roles.id"), nullable=False, index=True)
    permission_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("permissions.id"), nullable=False, index=True)
    field_mask: Mapped[Optional[dict]] = mapped_column(JSONType(), nullable=True)


class AuthUserSession(UUIDPrimaryKeyMixin, AuditTimestampMixin, Base):
    __tablename__ = "user_sessions"

    tenant_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True, default=DEFAULT_TENANT_ID, index=True)
    company_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("auth_users.id"), nullable=False, index=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(400), nullable=True)
    mfa_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AuthMfaFactor(UUIDPrimaryKeyMixin, AuditTimestampMixin, Base):
    __tablename__ = "mfa_factors"

    tenant_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True, default=DEFAULT_TENANT_ID, index=True)
    company_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("auth_users.id"), nullable=False, index=True)
    factor_type: Mapped[str] = mapped_column(String(10), nullable=False, default="totp")
    secret_encrypted: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True)
    recovery_codes_hash: Mapped[Optional[list]] = mapped_column(JSONType(), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class AuthPasswordHistory(UUIDPrimaryKeyMixin, AuditTimestampMixin, Base):
    __tablename__ = "password_history"

    tenant_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True, default=DEFAULT_TENANT_ID, index=True)
    company_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), nullable=True, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("auth_users.id"), nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)


class AuthLoginAttempt(CompanyScopedMixin, Base):
    __tablename__ = "login_attempts"

    email: Mapped[str] = mapped_column(String(150), nullable=False, index=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    succeeded: Mapped[bool] = mapped_column(Boolean, nullable=False)
    failure_reason: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)


# ---------------------------------------------------------------------------
# M03 Organization & M24 Admin (2 tables)
# ---------------------------------------------------------------------------


class OrgBusinessUnit(CompanyScopedMixin, Base):
    __tablename__ = "business_units"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_srs_bu_code"),)

    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)


class SysFeatureFlag(CompanyScopedMixin, Base):
    __tablename__ = "feature_flags"
    __table_args__ = (UniqueConstraint("company_id", "feature_code", name="uq_srs_feature_flag"),)

    feature_code: Mapped[str] = mapped_column(String(40), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    settings: Mapped[dict] = mapped_column(JSONType(), nullable=False, default=dict)


# ---------------------------------------------------------------------------
# M04 Master Data Management & M05 CRM (4 tables)
# ---------------------------------------------------------------------------


class MdmProductBarcode(CompanyScopedMixin, Base):
    __tablename__ = "product_barcodes"
    __table_args__ = (UniqueConstraint("company_id", "barcode", name="uq_srs_product_barcode"),)

    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False, index=True)
    barcode: Mapped[str] = mapped_column(String(50), nullable=False)
    uom_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_uoms.id"), nullable=False)


class MdmTaxRate(CompanyScopedMixin, Base):
    __tablename__ = "tax_rates"
    __table_args__ = (UniqueConstraint("tax_code_id", "effective_from", name="uq_srs_tax_rate_eff"),)

    tax_code_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_taxes.id"), nullable=False, index=True)
    rate_percent: Mapped[Decimal] = mapped_column(Numeric(7, 4), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    legal_reference: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)


class MdmPaymentTerm(CompanyScopedMixin, Base):
    __tablename__ = "payment_terms"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_srs_pay_term_code"),)

    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    due_days: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=0)
    discount_days: Mapped[Optional[int]] = mapped_column(SmallInteger, nullable=True)
    discount_percent: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)


class CrmCustomerContact(CompanyScopedMixin, Base):
    __tablename__ = "customer_contacts"

    customer_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("crm_customers.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    position: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


# ---------------------------------------------------------------------------
# M20 Budgets / Expense Lines (needed for FKs in M07 & M20) (2 tables)
# ---------------------------------------------------------------------------


class ExpBudgetLine(CompanyScopedMixin, Base):
    __tablename__ = "budget_lines"
    __table_args__ = (UniqueConstraint("parent_id", "line_no", name="uq_srs_budget_line"),)

    parent_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("exp_budgets.id"), nullable=False, index=True)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_accounts.id"), nullable=False)
    cost_center_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("org_cost_centers.id"), nullable=True)
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("org_departments.id"), nullable=True)
    fiscal_period_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_fiscal_periods.id"), nullable=False)
    budget_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    committed_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    actual_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))


class ExpClaimLine(CompanyScopedMixin, Base):
    __tablename__ = "expense_claim_lines"
    __table_args__ = (UniqueConstraint("parent_id", "line_no", name="uq_srs_exp_claim_line"),)

    parent_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("exp_claims.id"), nullable=False, index=True)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    expense_account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_accounts.id"), nullable=False)
    cost_center_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("org_cost_centers.id"), nullable=True)
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("prj_projects.id"), nullable=True)
    description: Mapped[str] = mapped_column(String(300), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    tax_code_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("mdm_taxes.id"), nullable=True)
    receipt_attachment_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("dms_documents.id"), nullable=True)
    budget_line_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("budget_lines.id"), nullable=True)


# ---------------------------------------------------------------------------
# M07 Purchasing, M14 AR, M15 AP (7 tables)
# ---------------------------------------------------------------------------


class PurSupplierContact(CompanyScopedMixin, Base):
    __tablename__ = "supplier_contacts"

    supplier_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pur_suppliers.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    phone: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class PurRequestLine(CompanyScopedMixin, Base):
    __tablename__ = "purchase_request_lines"
    __table_args__ = (UniqueConstraint("parent_id", "line_no", name="uq_srs_pr_line"),)

    parent_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pur_requisitions.id"), nullable=False, index=True)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    product_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=True)
    description: Mapped[str] = mapped_column(String(300), nullable=False)
    uom_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_uoms.id"), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    estimated_unit_cost: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    budget_line_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("budget_lines.id"), nullable=True)
    qty_ordered: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))


class ArCreditNote(CompanyScopedMixin, Base):
    __tablename__ = "credit_notes"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_srs_credit_note_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(40), nullable=False)
    doc_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT", index=True)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    exchange_rate: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False, default=Decimal("1.00000000"))
    customer_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("crm_customers.id"), nullable=False, index=True)
    sales_invoice_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("sales_invoices.id"), nullable=True)
    sales_return_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("sales_returns.id"), nullable=True)
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("acc_journal_entries.id"), nullable=True)
    reason: Mapped[str] = mapped_column(String(200), nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    tax_total: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    grand_total: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    amount_applied: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class ArCreditNoteLine(CompanyScopedMixin, Base):
    __tablename__ = "credit_note_lines"
    __table_args__ = (UniqueConstraint("parent_id", "line_no", name="uq_srs_cn_line"),)

    parent_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("credit_notes.id"), nullable=False, index=True)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    product_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=True)
    description: Mapped[str] = mapped_column(String(300), nullable=False)
    quantity: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("1.0000"))
    unit_price: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    tax_code_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("mdm_taxes.id"), nullable=True)
    line_net: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    line_tax: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    revenue_account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_accounts.id"), nullable=False)


class ArLedgerEntry(CompanyScopedMixin, Base):
    __tablename__ = "ar_ledger_entries"

    customer_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("crm_customers.id"), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    source_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("acc_journal_entries.id"), nullable=True)
    doc_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    amount_functional: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    open_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)


class ApDebitNote(CompanyScopedMixin, Base):
    __tablename__ = "debit_notes"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_srs_debit_note_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(40), nullable=False)
    doc_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT", index=True)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    exchange_rate: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False, default=Decimal("1.00000000"))
    supplier_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pur_suppliers.id"), nullable=False, index=True)
    supplier_invoice_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("pur_supplier_bills.id"), nullable=True)
    purchase_return_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("purchase_returns.id"), nullable=True)
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("acc_journal_entries.id"), nullable=True)
    reason: Mapped[str] = mapped_column(String(200), nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    tax_total: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    grand_total: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    amount_applied: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class ApLedgerEntry(CompanyScopedMixin, Base):
    __tablename__ = "ap_ledger_entries"

    supplier_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pur_suppliers.id"), nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    source_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("acc_journal_entries.id"), nullable=True)
    doc_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    amount_functional: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    open_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)


# ---------------------------------------------------------------------------
# M08 POS & M09 Inventory (6 tables)
# ---------------------------------------------------------------------------


class PosKhqrTransaction(CompanyScopedMixin, Base):
    __tablename__ = "khqr_transactions"
    __table_args__ = (UniqueConstraint("company_id", "bill_number", name="uq_srs_khqr_bill_no"),)

    source_type: Mapped[str] = mapped_column(String(25), nullable=False, index=True)
    source_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    integration_endpoint_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("integration_endpoints.id"), nullable=True)
    bill_number: Mapped[str] = mapped_column(String(25), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    qr_payload: Mapped[str] = mapped_column(Text, nullable=False)
    md5_hash: Mapped[Optional[str]] = mapped_column(String(32), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="pending")
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    external_ref: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PosPayment(CompanyScopedMixin, Base):
    __tablename__ = "pos_payments"
    __table_args__ = (UniqueConstraint("parent_id", "line_no", name="uq_srs_pos_payment_line"),)

    parent_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pos_orders.id"), nullable=False, index=True)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    payment_method_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_payment_methods.id"), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    amount_tendered: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    exchange_rate: Mapped[Decimal] = mapped_column(Numeric(18, 8), nullable=False, default=Decimal("1.00000000"))
    amount_applied: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    change_given: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    reference_no: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    khqr_transaction_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("khqr_transactions.id"), nullable=True)


class PosCashMovement(CompanyScopedMixin, Base):
    __tablename__ = "pos_cash_movements"

    shift_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("pos_shifts.id"), nullable=False, index=True)
    movement_type: Mapped[str] = mapped_column(String(12), nullable=False)
    currency_code: Mapped[str] = mapped_column(String(3), nullable=False, default="USD")
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    reason: Mapped[str] = mapped_column(String(200), nullable=False)
    approved_by: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("auth_users.id"), nullable=True)


class InvSerialNumber(CompanyScopedMixin, Base):
    __tablename__ = "serial_numbers"
    __table_args__ = (UniqueConstraint("company_id", "product_id", "serial_no", name="uq_srs_serial_no"),)

    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False, index=True)
    serial_no: Mapped[str] = mapped_column(String(60), nullable=False)
    status: Mapped[str] = mapped_column(String(15), nullable=False, default="in_stock", index=True)
    warehouse_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("wms_warehouses.id"), nullable=True)
    warranty_until: Mapped[Optional[date]] = mapped_column(Date, nullable=True)


class InvStockAdjustmentLine(CompanyScopedMixin, Base):
    __tablename__ = "stock_adjustment_lines"
    __table_args__ = (UniqueConstraint("parent_id", "line_no", name="uq_srs_adj_line"),)

    parent_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("inv_stock_adjustments.id"), nullable=False, index=True)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    bin_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("wms_bins.id"), nullable=True)
    lot_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("inv_cost_layers.id"), nullable=True)
    qty_change: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    unit_cost: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6), nullable=True)
    value_change: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))


class InvStockTransferLine(CompanyScopedMixin, Base):
    __tablename__ = "stock_transfer_lines"
    __table_args__ = (UniqueConstraint("parent_id", "line_no", name="uq_srs_trf_line"),)

    parent_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("wms_stock_transfers.id"), nullable=False, index=True)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    uom_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_uoms.id"), nullable=False)
    qty_shipped: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    qty_received: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    qty_discrepancy: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    lot_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("inv_cost_layers.id"), nullable=True)
    unit_cost: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6), nullable=True)


# ---------------------------------------------------------------------------
# M11 Manufacturing & M12 Projects (9 tables)
# ---------------------------------------------------------------------------


class MfgWorkCenter(CompanyScopedMixin, Base):
    __tablename__ = "work_centers"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_srs_wc_code"),)

    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    capacity_hours_per_day: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False, default=Decimal("8.00"))
    labour_rate_per_hour: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    overhead_rate_per_hour: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))


class MfgProductionPlan(CompanyScopedMixin, Base):
    __tablename__ = "production_plans"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_srs_prod_plan_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(40), nullable=False)
    doc_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT", index=True)
    horizon_start: Mapped[date] = mapped_column(Date, nullable=False)
    horizon_end: Mapped[date] = mapped_column(Date, nullable=False)
    demand_sources: Mapped[list] = mapped_column(JSONType(), nullable=False, default=list)
    mrp_result: Mapped[Optional[dict]] = mapped_column(JSONType(), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class MfgWorkOrderMaterial(CompanyScopedMixin, Base):
    __tablename__ = "work_order_materials"
    __table_args__ = (UniqueConstraint("parent_id", "line_no", name="uq_srs_wo_mat_line"),)

    parent_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mfg_work_orders.id"), nullable=False, index=True)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    product_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mdm_products.id"), nullable=False)
    required_qty: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    issued_qty: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    returned_qty: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    lot_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("inv_cost_layers.id"), nullable=True)
    unit_cost: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6), nullable=True)


class MfgWorkOrderOperation(CompanyScopedMixin, Base):
    __tablename__ = "work_order_operations"
    __table_args__ = (UniqueConstraint("parent_id", "line_no", name="uq_srs_wo_op_line"),)

    parent_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("mfg_work_orders.id"), nullable=False, index=True)
    line_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    work_center_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("work_centers.id"), nullable=False)
    sequence: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=10)
    planned_minutes: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    actual_minutes: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(15), nullable=False, default="pending")


class PrjTask(CompanyScopedMixin, Base):
    __tablename__ = "project_tasks"

    project_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("prj_projects.id"), nullable=False, index=True)
    parent_task_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("project_tasks.id"), nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    assignee_employee_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("hr_employees.id"), nullable=True)
    planned_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False, default=Decimal("0.00"))
    status: Mapped[str] = mapped_column(String(15), nullable=False, default="todo")
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)


class PrjMilestone(CompanyScopedMixin, Base):
    __tablename__ = "project_milestones"

    project_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("prj_projects.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    billing_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    status: Mapped[str] = mapped_column(String(15), nullable=False, default="open")
    sales_invoice_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("sales_invoices.id"), nullable=True)


class PrjBudgetLine(CompanyScopedMixin, Base):
    __tablename__ = "project_budget_lines"

    project_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("prj_projects.id"), nullable=False, index=True)
    cost_type: Mapped[str] = mapped_column(String(15), nullable=False)
    account_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("acc_accounts.id"), nullable=True)
    budget_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)


class PrjServiceContract(CompanyScopedMixin, Base):
    __tablename__ = "service_contracts"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_srs_srv_contract_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(40), nullable=False)
    doc_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT", index=True)
    customer_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("crm_customers.id"), nullable=False)
    project_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("prj_projects.id"), nullable=True)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    billing_frequency: Mapped[str] = mapped_column(String(12), nullable=False, default="monthly")
    recurring_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    next_billing_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True, index=True)
    auto_renew: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class PrjBillingSchedule(CompanyScopedMixin, Base):
    __tablename__ = "billing_schedules"

    source_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    source_id: Mapped[uuid.UUID] = mapped_column(GUID(), nullable=False, index=True)
    billing_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    sales_invoice_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("sales_invoices.id"), nullable=True)
    status: Mapped[str] = mapped_column(String(12), nullable=False, default="planned")


# ---------------------------------------------------------------------------
# M13 Accounting & M16 Cash & Banking (6 tables)
# ---------------------------------------------------------------------------


class AccFiscalYear(CompanyScopedMixin, Base):
    __tablename__ = "fiscal_years"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_srs_fy_code"),)

    code: Mapped[str] = mapped_column(String(10), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    closing_journal_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("acc_journal_entries.id"), nullable=True)


class AccPostingRuleConfig(CompanyScopedMixin, Base):
    __tablename__ = "posting_rules"
    __table_args__ = (UniqueConstraint("company_id", "posting_event", "rule_key", name="uq_srs_posting_rule"),)

    posting_event: Mapped[str] = mapped_column(String(40), nullable=False)
    rule_key: Mapped[str] = mapped_column(String(60), nullable=False, default="default")
    debit_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("acc_accounts.id"), nullable=True)
    credit_account_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("acc_accounts.id"), nullable=True)
    priority: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=100)


class AccAccountBalance(CompanyScopedMixin, Base):
    __tablename__ = "account_balances"
    __table_args__ = (
        UniqueConstraint("company_id", "account_id", "fiscal_period_id", "cost_center_id", name="uq_srs_acc_bal"),
    )

    account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_accounts.id"), nullable=False, index=True)
    fiscal_period_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_fiscal_periods.id"), nullable=False)
    cost_center_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("org_cost_centers.id"), nullable=True)
    opening_balance: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    period_debit: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    period_credit: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    closing_balance: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))


class CshFundTransfer(CompanyScopedMixin, Base):
    __tablename__ = "fund_transfers"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_srs_fund_trf_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(40), nullable=False)
    doc_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT", index=True)
    from_account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_bank_accounts.id"), nullable=False)
    to_account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_bank_accounts.id"), nullable=False)
    amount_from: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    amount_to: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    fee_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False, default=Decimal("0.0000"))
    reference_no: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    journal_entry_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("acc_journal_entries.id"), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class CshBankStatementImport(CompanyScopedMixin, Base):
    __tablename__ = "bank_statement_imports"
    __table_args__ = (UniqueConstraint("company_id", "file_hash", name="uq_srs_stmt_imp_hash"),)

    cash_bank_account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_bank_accounts.id"), nullable=False)
    statement_date_from: Mapped[date] = mapped_column(Date, nullable=False)
    statement_date_to: Mapped[date] = mapped_column(Date, nullable=False)
    opening_balance: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    closing_balance: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)
    file_key: Mapped[Optional[str]] = mapped_column(String(300), nullable=True)
    file_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class CshReconciliationMatch(CompanyScopedMixin, Base):
    __tablename__ = "reconciliation_matches"

    bank_reconciliation_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_bank_reconciliations.id"), nullable=False, index=True)
    statement_line_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("acc_bank_statement_lines.id"), nullable=True)
    journal_line_id: Mapped[Optional[uuid.UUID]] = mapped_column(GUID(), ForeignKey("acc_journal_lines.id"), nullable=True)
    match_type: Mapped[str] = mapped_column(String(12), nullable=False, default="manual")
    matched_amount: Mapped[Decimal] = mapped_column(Numeric(18, 4), nullable=False)


# ---------------------------------------------------------------------------
# M17 HR, M18 Payroll, M19 Fixed Assets (6 tables)
# ---------------------------------------------------------------------------


class HrLeaveType(CompanyScopedMixin, Base):
    __tablename__ = "leave_types"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_srs_leave_type_code"),)

    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_paid: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    annual_entitlement_days: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    accrual_method: Mapped[str] = mapped_column(String(10), nullable=False, default="monthly")
    requires_attachment: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)


class HrOvertimeRequest(CompanyScopedMixin, Base):
    __tablename__ = "overtime_requests"
    __table_args__ = (UniqueConstraint("company_id", "doc_no", name="uq_srs_ot_doc_no"),)

    doc_no: Mapped[str] = mapped_column(String(40), nullable=False)
    doc_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(25), nullable=False, default="DRAFT", index=True)
    employee_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("hr_employees.id"), nullable=False, index=True)
    ot_date: Mapped[date] = mapped_column(Date, nullable=False)
    ot_type: Mapped[str] = mapped_column(String(15), nullable=False, default="normal")
    planned_hours: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    actual_hours: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2), nullable=True)
    rate_multiplier: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False, default=Decimal("1.50"))
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class PaySalaryComponent(CompanyScopedMixin, Base):
    __tablename__ = "salary_components"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_srs_sal_comp_code"),)

    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    component_type: Mapped[str] = mapped_column(String(15), nullable=False)
    calc_method: Mapped[str] = mapped_column(String(15), nullable=False, default="fixed")
    formula: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    taxable_tos: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    fringe_benefit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    nssf_contributable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    gl_account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_accounts.id"), nullable=False)


class PaySalaryStructure(CompanyScopedMixin, Base):
    __tablename__ = "salary_structures"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_srs_sal_struct_code"),)

    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    components: Mapped[list] = mapped_column(JSONType(), nullable=False, default=list)
    pay_frequency: Mapped[str] = mapped_column(String(15), nullable=False, default="monthly")


class PayEmployeeSalaryAssignment(CompanyScopedMixin, Base):
    __tablename__ = "employee_salary_assignments"
    __table_args__ = (UniqueConstraint("employee_id", "effective_from", name="uq_srs_emp_sal_eff"),)

    employee_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("hr_employees.id"), nullable=False, index=True)
    salary_structure_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("salary_structures.id"), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    component_values: Mapped[dict] = mapped_column(JSONType(), nullable=False, default=dict)


class FamAssetCategory(CompanyScopedMixin, Base):
    __tablename__ = "asset_categories"
    __table_args__ = (UniqueConstraint("company_id", "code", name="uq_srs_asset_cat_code"),)

    code: Mapped[str] = mapped_column(String(20), nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    depreciation_method: Mapped[str] = mapped_column(String(10), nullable=False, default="SL")
    useful_life_months: Mapped[int] = mapped_column(SmallInteger, nullable=False, default=60)
    tax_depreciation_class: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    asset_account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_accounts.id"), nullable=False)
    accum_depr_account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_accounts.id"), nullable=False)
    depr_expense_account_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("acc_accounts.id"), nullable=False)
