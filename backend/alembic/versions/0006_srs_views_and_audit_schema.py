"""Create PostgreSQL audit/erp logical schemas + views and append-only trigger on acc_journal_lines.

Revision ID: 0006_srs_views_and_audit_schema
Revises: 0005_srs_185_tables_and_triggers
Create Date: 2026-12-05
"""

from alembic import op
from sqlalchemy import text

revision = "0006_srs_views_and_audit_schema"
down_revision = "0005_srs_185_tables_and_triggers"
branch_labels = None
depends_on = None

SCHEMA_AUDIT_SQL = "CREATE SCHEMA IF NOT EXISTS audit"
SCHEMA_ERP_SQL = "CREATE SCHEMA IF NOT EXISTS erp"

VIEWS_SQL = """
DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['sys_audit_logs', 'login_attempts', 'integration_logs']
    LOOP
        IF to_regclass('public.' || tbl) IS NOT NULL THEN
            EXECUTE format('CREATE OR REPLACE VIEW audit.%I AS SELECT * FROM public.%I', tbl, tbl);
        END IF;
    END LOOP;
    IF to_regclass('public.acc_journal_lines') IS NOT NULL THEN
        EXECUTE 'DROP TRIGGER IF EXISTS trg_acc_journal_lines_immutable ON acc_journal_lines';
        EXECUTE 'CREATE TRIGGER trg_acc_journal_lines_immutable BEFORE UPDATE OR DELETE ON acc_journal_lines FOR EACH ROW EXECUTE FUNCTION prevent_append_only_mutation()';
    END IF;
END $$;
"""


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        bind.execute(text(SCHEMA_AUDIT_SQL))
        bind.execute(text(SCHEMA_ERP_SQL))
        bind.execute(text(VIEWS_SQL))


def downgrade() -> None:
    pass
