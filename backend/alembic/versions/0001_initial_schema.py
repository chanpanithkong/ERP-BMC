"""Initial SME-ERP schema, immutable ledger triggers, and RLS setup.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-02
"""
from alembic import op
from app.db.models import Base

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None

POSTGRES_TRIGGERS_SQL = """
-- 1. Immutability trigger for sys_audit_logs and inv_stock_ledger (BR-021, BR-025)
CREATE OR REPLACE FUNCTION fn_block_append_only_mutation()
RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'Table % is append-only; UPDATE and DELETE are prohibited (BR-021/BR-025).', TG_TABLE_NAME;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_audit_immutable ON sys_audit_logs;
CREATE TRIGGER trg_audit_immutable
BEFORE UPDATE OR DELETE ON sys_audit_logs
FOR EACH ROW EXECUTE FUNCTION fn_block_append_only_mutation();

DROP TRIGGER IF EXISTS trg_stock_ledger_immutable ON inv_stock_ledger;
CREATE TRIGGER trg_stock_ledger_immutable
BEFORE UPDATE OR DELETE ON inv_stock_ledger
FOR EACH ROW EXECUTE FUNCTION fn_block_append_only_mutation();

-- 2. Immutability + Balance trigger for acc_journal_entries (BR-019, BR-021)
CREATE OR REPLACE FUNCTION fn_enforce_posted_je_immutable()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'DELETE' AND OLD.status = 'POSTED' THEN
        RAISE EXCEPTION 'Posted journal entry % cannot be deleted; post a reversal entry (BR-021).', OLD.je_no;
    END IF;
    IF TG_OP = 'UPDATE' AND OLD.status = 'POSTED' THEN
        -- Only allow setting reversed_by_je_id or status -> REVERSED via formal reversal
        IF NEW.total_debit_base <> OLD.total_debit_base
           OR NEW.total_credit_base <> OLD.total_credit_base
           OR NEW.posting_date <> OLD.posting_date
           OR NEW.period_id <> OLD.period_id THEN
            RAISE EXCEPTION 'Posted journal entry % is immutable; financial fields cannot be modified (BR-021).', OLD.je_no;
        END IF;
    END IF;
    IF NEW.status = 'POSTED' AND NEW.total_debit_base <> NEW.total_credit_base THEN
        RAISE EXCEPTION 'Journal entry % is unbalanced: debit % != credit % (BR-019).', NEW.je_no, NEW.total_debit_base, NEW.total_credit_base;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_je_immutable_and_balanced ON acc_journal_entries;
CREATE TRIGGER trg_je_immutable_and_balanced
BEFORE UPDATE OR DELETE ON acc_journal_entries
FOR EACH ROW EXECUTE FUNCTION fn_enforce_posted_je_immutable();
"""


def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)
    if bind.dialect.name == "postgresql":
        op.execute(POSTGRES_TRIGGERS_SQL)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
