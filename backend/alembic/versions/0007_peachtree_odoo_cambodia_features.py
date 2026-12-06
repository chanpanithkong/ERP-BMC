"""Add LIFO costing constraint, Cambodia tax filings, open-banking connections, and document chatter messages.

Revision ID: 0007_peachtree_odoo_cambodia_features
Revises: 0006_srs_views_and_audit_schema
Create Date: 2026-12-06
"""

from alembic import op
from sqlalchemy import text

revision = "0007_lifo_gdt_ux_features"
down_revision = "0006_srs_views_and_audit_schema"
branch_labels = None
depends_on = None

_UPGRADE_STMTS = [
    "ALTER TABLE mdm_products DROP CONSTRAINT IF EXISTS ck_product_costing",
    """ALTER TABLE mdm_products
        ADD CONSTRAINT ck_product_costing
        CHECK (costing_method IN ('FIFO', 'LIFO', 'WAC', 'SPECIFIC_ID'))""",
    """CREATE TABLE IF NOT EXISTS acc_cambodia_tax_filings (
        id UUID PRIMARY KEY,
        company_id UUID NOT NULL REFERENCES org_companies(id),
        tenant_id UUID DEFAULT '00000000-0000-0000-0000-000000000001',
        form_code VARCHAR(30) NOT NULL,
        tax_year INTEGER NOT NULL,
        tax_month INTEGER NULL,
        status VARCHAR(20) NOT NULL DEFAULT 'DRAFT',
        filing_date DATE NOT NULL,
        taxable_sales_base NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
        output_vat_base NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
        input_vat_base NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
        net_vat_payable_base NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
        wht_tax_base NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
        tos_tax_khr NUMERIC(18, 2) NOT NULL DEFAULT 0.00,
        ptoi_base NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
        total_tax_due_base NUMERIC(18, 4) NOT NULL DEFAULT 0.0000,
        total_tax_due_khr NUMERIC(18, 2) NOT NULL DEFAULT 0.00,
        fx_rate_khr NUMERIC(18, 4) NOT NULL DEFAULT 4050.0000,
        line_items JSONB NOT NULL DEFAULT '{}'::jsonb,
        notes TEXT NOT NULL DEFAULT '',
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        created_by UUID NULL,
        updated_by UUID NULL,
        deleted_at TIMESTAMPTZ NULL,
        version INTEGER NOT NULL DEFAULT 1
    )""",
    "CREATE INDEX IF NOT EXISTS ix_acc_kh_tax_company_form ON acc_cambodia_tax_filings (company_id, form_code, tax_year)",
    """CREATE TABLE IF NOT EXISTS cash_bank_connections (
        id UUID PRIMARY KEY,
        company_id UUID NOT NULL REFERENCES org_companies(id),
        tenant_id UUID DEFAULT '00000000-0000-0000-0000-000000000001',
        bank_account_id UUID NOT NULL REFERENCES acc_bank_accounts(id),
        provider VARCHAR(40) NOT NULL DEFAULT 'ABA_OPEN_API',
        account_number_mask VARCHAR(40) NOT NULL DEFAULT '****0001',
        api_endpoint_url VARCHAR(255) NULL,
        sync_mode VARCHAR(20) NOT NULL DEFAULT 'SANDBOX',
        status VARCHAR(20) NOT NULL DEFAULT 'CONNECTED',
        last_synced_at TIMESTAMPTZ NULL,
        last_cursor VARCHAR(120) NULL,
        config JSONB NOT NULL DEFAULT '{}'::jsonb,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        created_by UUID NULL,
        updated_by UUID NULL,
        deleted_at TIMESTAMPTZ NULL,
        version INTEGER NOT NULL DEFAULT 1
    )""",
    """CREATE TABLE IF NOT EXISTS doc_chatter_messages (
        id UUID PRIMARY KEY,
        company_id UUID NOT NULL REFERENCES org_companies(id),
        tenant_id UUID DEFAULT '00000000-0000-0000-0000-000000000001',
        entity_type VARCHAR(60) NOT NULL,
        entity_id UUID NOT NULL,
        author_user_id UUID NOT NULL,
        author_name VARCHAR(120) NOT NULL,
        message_type VARCHAR(20) NOT NULL DEFAULT 'NOTE',
        body TEXT NOT NULL,
        mentioned_user_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
        attachment_ids JSONB NOT NULL DEFAULT '[]'::jsonb,
        created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        created_by UUID NULL,
        updated_by UUID NULL,
        deleted_at TIMESTAMPTZ NULL,
        version INTEGER NOT NULL DEFAULT 1
    )""",
    "CREATE INDEX IF NOT EXISTS ix_doc_chatter_entity ON doc_chatter_messages (company_id, entity_type, entity_id)",
]


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for stmt in _UPGRADE_STMTS:
            bind.execute(text(stmt))


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for stmt in [
            "DROP TABLE IF EXISTS doc_chatter_messages",
            "DROP TABLE IF EXISTS cash_bank_connections",
            "DROP TABLE IF EXISTS acc_cambodia_tax_filings",
            "ALTER TABLE mdm_products DROP CONSTRAINT IF EXISTS ck_product_costing",
            """ALTER TABLE mdm_products
                ADD CONSTRAINT ck_product_costing
                CHECK (costing_method IN ('FIFO', 'WAC', 'SPECIFIC_ID'))""",
        ]:
            bind.execute(text(stmt))
