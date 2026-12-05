"""Add 48 SRS v1.0 tables (185 total), RLS policies, and append-only ledger immutability triggers.

Revision ID: 0005_srs_185_tables_and_triggers
Revises: 0004_rls_app_role
Create Date: 2026-12-05
"""

from alembic import op
from sqlalchemy import text

from app.db.models import Base

revision = "0005_srs_185_tables_and_triggers"
down_revision = "0004_rls_app_role"
branch_labels = None
depends_on = None

RLS_NEW_TABLES_SQL = """
DO $$
DECLARE
    rec RECORD;
    pol_name TEXT;
BEGIN
    FOR rec IN
        SELECT c1.table_name
        FROM information_schema.columns c1
        JOIN information_schema.columns c2
          ON c1.table_schema = c2.table_schema AND c1.table_name = c2.table_name
        WHERE c1.table_schema = 'public'
          AND c1.column_name = 'tenant_id'
          AND c2.column_name = 'company_id'
          AND c1.table_name NOT IN ('auth_users', 'auth_refresh_sessions', 'tenants')
    LOOP
        pol_name := 'rls_tenant_company_' || rec.table_name;
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', rec.table_name);
        EXECUTE format('DROP POLICY IF EXISTS %I ON %I', pol_name, rec.table_name);
        EXECUTE format(
            'CREATE POLICY %I ON %I USING ('
            '  (NULLIF(current_setting(''app.tenant_id'', true), '''') IS NULL OR tenant_id = NULLIF(current_setting(''app.tenant_id'', true), '''')::uuid) '
            '  AND (NULLIF(current_setting(''app.company_id'', true), '''') IS NULL OR company_id = NULLIF(current_setting(''app.company_id'', true), '''')::uuid)'
            ')',
            pol_name,
            rec.table_name
        );
    END LOOP;
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'erp_rls_verify') THEN
        GRANT SELECT ON ALL TABLES IN SCHEMA public TO erp_rls_verify;
    END IF;
END $$;
"""

TRIGGER_FUNC_SQL = """
CREATE OR REPLACE FUNCTION prevent_append_only_mutation()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'Table % is append-only per SRS Section 10.1/NFR; % is forbidden', TG_TABLE_NAME, TG_OP;
END;
$$ LANGUAGE plpgsql;
"""

ATTACH_TRIGGERS_SQL = """
DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['sys_audit_logs', 'inv_stock_ledger', 'ar_ledger_entries', 'ap_ledger_entries', 'login_attempts']
    LOOP
        IF to_regclass('public.' || tbl) IS NOT NULL THEN
            EXECUTE format('DROP TRIGGER IF EXISTS trg_%I_immutable ON %I', tbl, tbl);
            EXECUTE format(
                'CREATE TRIGGER trg_%I_immutable BEFORE UPDATE OR DELETE ON %I FOR EACH ROW EXECUTE FUNCTION prevent_append_only_mutation()',
                tbl, tbl
            );
        END IF;
    END LOOP;
END $$;
"""


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)
    if bind.dialect.name == "postgresql":
        bind.execute(text(RLS_NEW_TABLES_SQL))
        bind.execute(text(TRIGGER_FUNC_SQL))
        bind.execute(text(ATTACH_TRIGGERS_SQL))


def downgrade() -> None:
    pass
