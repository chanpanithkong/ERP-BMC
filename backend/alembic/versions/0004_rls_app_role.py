"""Create dedicated non-superuser PostgreSQL RLS verification role.

Revision ID: 0004_rls_app_role
Revises: 0003_rls_policies
Create Date: 2026-12-03
"""
from alembic import op
from sqlalchemy import text

revision = "0004_rls_app_role"
down_revision = "0003_rls_policies"
branch_labels = None
depends_on = None

ROLE_SQL = """
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'erp_rls_verify') THEN
        CREATE ROLE erp_rls_verify NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOLOGIN;
    END IF;
    GRANT USAGE ON SCHEMA public TO erp_rls_verify;
    GRANT SELECT ON ALL TABLES IN SCHEMA public TO erp_rls_verify;
END $$;
"""


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        bind.execute(text(ROLE_SQL))


def downgrade() -> None:
    pass
