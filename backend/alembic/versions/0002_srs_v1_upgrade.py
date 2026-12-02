"""SRS v1.0 schema alignment: tenants, tenant_id columns, hash-chained audit logs, and normalized tables.

Revision ID: 0002_srs_v1_upgrade
Revises: 0001_initial_schema
Create Date: 2026-12-02
"""
from alembic import op
from sqlalchemy import text

from app.db.models import Base

revision = "0002_srs_v1_upgrade"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None

POSTGRES_UPGRADE_STATEMENTS = [
    """INSERT INTO tenants (id, code, name, plan_code, status, max_companies, max_users, created_at, updated_at, version)
    VALUES (
        '00000000-0000-0000-0000-000000000001',
        'DEFAULT',
        'ICT BMC Default Enterprise Tenant',
        'ENTERPRISE',
        'ACTIVE',
        25,
        1000,
        NOW(),
        NOW(),
        1
    )
    ON CONFLICT (id) DO NOTHING""",
    """UPDATE org_companies SET tenant_id = '00000000-0000-0000-0000-000000000001' WHERE tenant_id IS NULL""",
    """DO $$
    DECLARE
        rec RECORD;
    BEGIN
        FOR rec IN
            SELECT table_name
            FROM information_schema.columns
            WHERE table_schema = 'public' AND column_name = 'company_id'
        LOOP
            EXECUTE format('ALTER TABLE %I ADD COLUMN IF NOT EXISTS tenant_id UUID DEFAULT ''00000000-0000-0000-0000-000000000001''', rec.table_name);
            EXECUTE format('CREATE INDEX IF NOT EXISTS %I ON %I (tenant_id)', 'ix_' || rec.table_name || '_tenant_id', rec.table_name);
        END LOOP;
    END $$""",
    """ALTER TABLE sys_audit_logs ADD COLUMN IF NOT EXISTS prev_hash VARCHAR(64)""",
    """ALTER TABLE sys_audit_logs ADD COLUMN IF NOT EXISTS row_hash VARCHAR(64)""",
    """ALTER TABLE sys_idempotency_keys ADD COLUMN IF NOT EXISTS request_hash VARCHAR(64)""",
]


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)
    if bind.dialect.name == "postgresql":
        for stmt in POSTGRES_UPGRADE_STATEMENTS:
            bind.execute(text(stmt))


def downgrade() -> None:
    pass
