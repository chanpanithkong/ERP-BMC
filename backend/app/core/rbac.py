from dataclasses import dataclass
from typing import Any, Iterable, Optional
from uuid import UUID

from app.core.exceptions import forbidden

# 22 Enterprise Roles (Table 16.1)
ROLE_MATRIX: dict[str, dict[str, Any]] = {
    "SUPER_ADMIN": {
        "scope": "TENANT",
        "permissions": {"system.*", "auth.*", "org.*", "dashboard.view", "reports.export", "approvals.view"},
        "confidential": set(),
    },
    "COMPANY_ADMIN": {
        "scope": "COMPANY",
        "permissions": {
            "org.*", "mdm.*", "auth.*", "approvals.*", "docs.*", "system.*", "dashboard.view", "reports.view",
        },
        "confidential": set(),
    },
    "BUSINESS_OWNER": {
        "scope": "COMPANY",
        "permissions": {
            "dashboard.view", "crm.view", "sales.view", "sales.approve", "sales.reject", "sales.export",
            "purchasing.view", "purchasing.approve", "purchasing.reject", "purchasing.export",
            "pos.view", "inventory.view", "wms.view", "accounting.view", "accounting.export",
            "hr.view", "payroll.view", "payroll.approve", "payroll.reject", "expenses.view",
            "expenses.approve", "expenses.reject", "fixed_assets.view", "mfg.view", "projects.view",
            "approvals.view", "approvals.decide", "reports.view", "reports.export",
        },
        "confidential": {"confidential.salary", "confidential.cost", "confidential.pii"},
    },
    "GENERAL_MANAGER": {
        "scope": "COMPANY",
        "permissions": {
            "dashboard.view", "crm.view", "sales.view", "sales.approve", "sales.reject", "sales.export",
            "purchasing.view", "purchasing.approve", "purchasing.reject", "purchasing.export",
            "pos.view", "inventory.view", "wms.view", "accounting.view", "accounting.export",
            "hr.view", "hr.approve", "payroll.view", "payroll.approve", "expenses.view",
            "expenses.approve", "expenses.reject", "approvals.view", "approvals.decide",
            "reports.view", "reports.export", "mfg.view", "projects.view", "fixed_assets.view",
        },
        "confidential": {"confidential.cost", "confidential.salary"},
    },
    "BRANCH_MANAGER": {
        "scope": "BRANCH",
        "permissions": {
            "dashboard.view", "crm.view", "sales.view", "sales.approve", "sales.reject", "sales.export",
            "pos.view", "pos.override", "purchasing.view", "purchasing.approve", "purchasing.reject",
            "inventory.view", "wms.view", "hr.view", "hr.approve", "expenses.view", "expenses.approve",
            "approvals.view", "approvals.decide", "reports.view", "reports.export",
        },
        "confidential": {"confidential.cost"},
    },
    "FINANCE_MANAGER": {
        "scope": "COMPANY",
        "permissions": {
            "dashboard.view", "org.period", "mdm.view", "mdm.create", "mdm.update", "crm.view",
            "sales.view", "sales.create", "sales.update", "sales.approve", "sales.post", "sales.export",
            "purchasing.view", "purchasing.create", "purchasing.update", "purchasing.approve", "purchasing.post", "purchasing.override_match",
            "inventory.view", "accounting.*", "ar.*", "ap.*", "banking.*",
            "payroll.view", "payroll.approve", "payroll.post", "expenses.*", "fixed_assets.*",
            "approvals.view", "approvals.decide", "reports.*",
        },
        "confidential": {"confidential.salary", "confidential.cost", "confidential.pii"},
    },
    "ACCOUNTANT": {
        "scope": "COMPANY",
        "permissions": {
            "dashboard.view", "mdm.view", "crm.view", "sales.view", "sales.create", "sales.update",
            "sales.post", "sales.export", "purchasing.view", "purchasing.create", "purchasing.post",
            "inventory.view", "accounting.view", "accounting.create", "accounting.update", "accounting.delete",
            "accounting.post", "accounting.reverse", "accounting.export", "ar.*", "ap.*", "banking.*",
            "expenses.view", "expenses.create", "expenses.post", "fixed_assets.view", "fixed_assets.create",
            "fixed_assets.post", "reports.view", "reports.export",
        },
        "confidential": {"confidential.cost"},
    },
    "AUDITOR": {
        "scope": "COMPANY",
        "permissions": {
            "dashboard.view", "org.view", "mdm.view", "crm.view", "sales.view", "purchasing.view",
            "pos.view", "inventory.view", "wms.view", "accounting.view", "ar.view", "ap.view", "banking.view",
            "hr.view", "payroll.view", "expenses.view", "fixed_assets.view", "mfg.view", "projects.view",
            "system.audit_logs", "reports.view", "reports.export",
        },
        "confidential": {"confidential.salary", "confidential.cost", "confidential.pii"},
    },
    "SALES_MANAGER": {
        "scope": "BRANCH",
        "permissions": {
            "dashboard.view", "mdm.view", "crm.*", "sales.*", "inventory.view", "reports.view", "reports.export",
            "approvals.view", "approvals.decide",
        },
        "confidential": {"confidential.cost"},
    },
    "SALES_OFFICER": {
        "scope": "OWN",
        "permissions": {
            "dashboard.view", "mdm.view", "crm.view", "crm.create", "crm.update",
            "sales.view", "sales.create", "sales.update", "sales.delete", "sales.export", "inventory.view",
        },
        "confidential": set(),
    },
    "PURCHASING_MANAGER": {
        "scope": "BRANCH",
        "permissions": {
            "dashboard.view", "mdm.view", "purchasing.*", "inventory.view", "approvals.view", "approvals.decide",
            "reports.view", "reports.export",
        },
        "confidential": {"confidential.cost"},
    },
    "PURCHASING_OFFICER": {
        "scope": "OWN",
        "permissions": {
            "dashboard.view", "mdm.view", "purchasing.view", "purchasing.create", "purchasing.update",
            "purchasing.delete", "purchasing.export", "inventory.view",
        },
        "confidential": {"confidential.cost"},
    },
    "INVENTORY_MANAGER": {
        "scope": "COMPANY",
        "permissions": {
            "dashboard.view", "mdm.*", "inventory.*", "wms.*", "purchasing.view", "sales.view",
            "approvals.view", "approvals.decide", "reports.view", "reports.export",
        },
        "confidential": {"confidential.cost"},
    },
    "WAREHOUSE_STAFF": {
        "scope": "BRANCH",
        "permissions": {
            "mdm.view", "inventory.view", "inventory.create", "wms.view", "wms.create", "wms.update",
            "purchasing.view", "purchasing.receive", "sales.view", "sales.deliver",
        },
        "confidential": set(),
    },
    "CASHIER": {
        "scope": "BRANCH",
        "permissions": {"mdm.view", "crm.view", "crm.create", "pos.view", "pos.create", "pos.update", "pos.post"},
        "confidential": set(),
    },
    "HR_MANAGER": {
        "scope": "COMPANY",
        "permissions": {
            "dashboard.view", "hr.*", "payroll.view", "expenses.view", "expenses.approve",
            "approvals.view", "approvals.decide", "reports.view", "reports.export",
        },
        "confidential": {"confidential.salary", "confidential.pii"},
    },
    "PAYROLL_OFFICER": {
        "scope": "COMPANY",
        "permissions": {
            "dashboard.view", "hr.view", "payroll.view", "payroll.create", "payroll.update",
            "payroll.post", "payroll.export", "reports.view", "reports.export",
        },
        "confidential": {"confidential.salary", "confidential.pii"},
    },
    "PROJECT_MANAGER": {
        "scope": "DEPARTMENT",
        "permissions": {
            "dashboard.view", "projects.*", "expenses.view", "expenses.approve",
            "approvals.view", "approvals.decide", "reports.view", "reports.export",
        },
        "confidential": set(),
    },
    "PRODUCTION_MANAGER": {
        "scope": "BRANCH",
        "permissions": {
            "dashboard.view", "mdm.view", "inventory.view", "wms.view", "mfg.*",
            "approvals.view", "approvals.decide", "reports.view", "reports.export",
        },
        "confidential": {"confidential.cost"},
    },
    "EMPLOYEE": {
        "scope": "OWN",
        "permissions": {"hr.self", "expenses.view", "expenses.create", "projects.timesheet", "docs.view"},
        "confidential": set(),
    },
    "APPROVER": {
        "scope": "BRANCH",
        "permissions": {"approvals.view", "approvals.decide", "dashboard.view"},
        "confidential": set(),
    },
    "READ_ONLY": {
        "scope": "COMPANY",
        "permissions": {
            "dashboard.view", "org.view", "mdm.view", "crm.view", "sales.view", "purchasing.view",
            "inventory.view", "wms.view", "accounting.view", "reports.view",
        },
        "confidential": set(),
    },
}


@dataclass
class CurrentUserContext:
    user_id: UUID
    username: str
    email: str
    company_id: UUID
    branch_ids: list[UUID]
    active_branch_id: Optional[UUID]
    roles: list[str]
    permissions: set[str]
    confidential_scopes: set[str]
    is_super_admin: bool = False


def expand_role_permissions(roles: Iterable[str]) -> tuple[set[str], set[str]]:
    perms: set[str] = set()
    conf: set[str] = set()
    for role in roles:
        spec = ROLE_MATRIX.get(role.upper())
        if spec:
            perms |= spec["permissions"]
            conf |= spec["confidential"]
    return perms, conf


def has_permission(user_permissions: set[str], required: str) -> bool:
    if required in user_permissions or "*" in user_permissions:
        return True
    module_prefix = required.split(".")[0]
    if f"{module_prefix}.*" in user_permissions:
        return True
    return False


def enforce_permission(ctx: CurrentUserContext, required: str) -> None:
    if ctx.is_super_admin and required.startswith(("system.", "auth.", "org.", "dashboard.", "reports.")):
        return
    if not has_permission(ctx.permissions, required):
        raise forbidden(f"Missing required permission: {required}")


def enforce_company_scope(ctx: CurrentUserContext, record_company_id: UUID) -> None:
    if not ctx.is_super_admin and ctx.company_id != record_company_id:
        raise forbidden("Cross-company access denied (BR-001)")


def enforce_branch_scope(ctx: CurrentUserContext, record_branch_id: Optional[UUID]) -> None:
    if record_branch_id is None:
        return
    if ctx.is_super_admin or "COMPANY" in {ROLE_MATRIX.get(r, {}).get("scope") for r in ctx.roles}:
        return
    if ctx.branch_ids and record_branch_id not in ctx.branch_ids:
        raise forbidden("Cross-branch access denied (BR-001)")


def enforce_sod(created_by: Optional[UUID], actor_id: UUID, action: str = "approve") -> None:
    """BR-026 / FR-146: Strict Segregation of Duties — creator cannot approve own document."""
    if created_by is not None and created_by == actor_id:
        raise forbidden(f"Segregation of Duties violation: creator cannot {action} their own document (BR-026)")


def mask_confidential_fields(
    data: dict[str, Any],
    ctx: CurrentUserContext,
    salary_fields: tuple[str, ...] = ("base_salary", "gross_pay", "gross_khr", "net_pay_base", "net_pay_khr"),
    cost_fields: tuple[str, ...] = ("standard_cost", "unit_cost_base", "gross_margin", "margin_pct"),
    pii_fields: tuple[str, ...] = ("national_id", "passport_no", "nssf_no"),
) -> dict[str, Any]:
    """FR-020: Strip or mask confidential salary, cost, and PII fields unless authorized."""
    out = dict(data)
    if "confidential.salary" not in ctx.confidential_scopes:
        for f in salary_fields:
            if f in out:
                out[f] = "***MASKED***"
    if "confidential.cost" not in ctx.confidential_scopes:
        for f in cost_fields:
            if f in out:
                out[f] = "***MASKED***"
    if "confidential.pii" not in ctx.confidential_scopes:
        for f in pii_fields:
            if f in out and out[f]:
                val = str(out[f])
                out[f] = f"***{val[-4:]}" if len(val) > 4 else "****"
    return out
