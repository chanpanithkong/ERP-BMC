"""Enable PostgreSQL Row-Level Security (RLS) policies on tenant/company-scoped tables.

Revision ID: 0003_rls_policies
Revises: 0002_srs_v1_upgrade
Create Date: 2026-12-02
"""
from alembic import op
from sqlalchemy import text

revision = "0003_rls_policies"
down_revision = "0002_srs_v1_upgrade"
branch_labels = None
depends_on = None

RLS_POLICY_SQL = """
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
END $$;
"""


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        bind.execute(text(RLS_POLICY_SQL))


def downgrade() -> None:
    pass
