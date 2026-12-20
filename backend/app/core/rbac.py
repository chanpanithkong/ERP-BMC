from dataclasses import dataclass, field
from typing import Any, Iterable, Optional
from uuid import UUID

from app.core.exceptions import forbidden, not_found, stale_version
from app.core.srs_permissions import SRS_PERMISSION_CODES

# SRS v1.0 Section 16: Action codes V, C, U, D, A, J, P, R, X, E, M
SRS_ACTION_ALIASES: dict[str, str] = {
    "V": "view",
    "C": "create",
    "U": "update",
    "D": "delete",
    "A": "approve",
    "J": "reject",
    "P": "post",
    "R": "reverse",
    "X": "export",
    "E": "execute",
    "M": "manage",
}
ACTION_TO_SRS_LETTER: dict[str, str] = {v: k for k, v in SRS_ACTION_ALIASES.items()}

SRS_MODULE_ALIASES: dict[str, tuple[str, ...]] = {
    "dsh": ("dashboard", "dsh"),
    "iam": ("auth", "iam"),
    "org": ("org",),
    "mdm": ("mdm", "master"),
    "crm": ("crm",),
    "sal": ("sales", "sal"),
    "pur": ("purchasing", "pur"),
    "pos": ("pos",),
    "inv": ("inventory", "inv"),
    "wms": ("wms", "warehouse"),
    "mfg": ("mfg", "manufacturing"),
    "prj": ("projects", "prj"),
    "gl": ("accounting", "gl"),
    "ar": ("receivables", "ar"),
    "ap": ("payables", "ap"),
    "csh": ("cash", "banking", "csh"),
    "hr": ("hr",),
    "pay": ("payroll", "pay"),
    "fa": ("fixed_assets", "assets", "fa"),
    "exp": ("expenses", "exp"),
    "wf": ("approvals", "workflow", "wf"),
    "rpt": ("reports", "rpt"),
    "ntf": ("docs", "ntf", "notifications"),
    "adm": ("system", "platform", "adm"),
}

INTERNAL_TO_SRS_MODULE: dict[str, str] = {
    alias: srs_mod for srs_mod, aliases in SRS_MODULE_ALIASES.items() for alias in aliases
}

# 22 Enterprise Roles short-code aliases (Section 16.1)
ROLE_SHORT_CODES: dict[str, str] = {
    "SA": "SUPER_ADMIN",
    "CA": "COMPANY_ADMIN",
    "BO": "BUSINESS_OWNER",
    "GM": "GENERAL_MANAGER",
    "BM": "BRANCH_MANAGER",
    "FM": "FINANCE_MANAGER",
    "AC": "ACCOUNTANT",
    "AU": "AUDITOR",
    "SM": "SALES_MANAGER",
    "SO": "SALES_OFFICER",
    "PM": "PURCHASING_MANAGER",
    "PO": "PURCHASING_OFFICER",
    "IM": "INVENTORY_MANAGER",
    "WS": "WAREHOUSE_STAFF",
    "CS": "CASHIER",
    "HM": "HR_MANAGER",
    "PY": "PAYROLL_OFFICER",
    "PJ": "PROJECT_MANAGER",
    "PR": "PRODUCTION_MANAGER",
    "EM": "EMPLOYEE",
    "AP": "APPROVER",
    "RO": "READ_ONLY",
}

PORTAL_ROLE_SHORT_CODES: dict[str, str] = {
    "CU": "CUSTOMER",
}

PORTAL_ROLE_MATRIX: dict[str, dict[str, Any]] = {
    "CUSTOMER": {
        "short": "CU",
        "scope": "OWN",
        "record_scope": "own",
        "permissions": {
            "customer_portal.*",
            "docs.view",
            "docs.create",
            "ntf.view",
            "notifications.view",
        },
        "confidential": set(),
    },
}

MANDATORY_MFA_ROLES: set[str] = {"SUPER_ADMIN", "COMPANY_ADMIN", "FINANCE_MANAGER", "PAYROLL_OFFICER"}

# 22 Enterprise Roles (Table 16.1)
ROLE_MATRIX: dict[str, dict[str, Any]] = {
    "SUPER_ADMIN": {
        "short": "SA",
        "scope": "TENANT",
        "record_scope": "all",
        "permissions": {"system.*", "auth.*", "iam.*", "org.*", "platform.*", "dashboard.view", "reports.export", "approvals.view"},
        "confidential": set(),
    },
    "COMPANY_ADMIN": {
        "short": "CA",
        "scope": "COMPANY",
        "record_scope": "all",
        "permissions": {
            "org.*", "mdm.*", "master.*", "auth.*", "iam.*", "approvals.*", "workflow.*", "docs.*", "system.*", "dashboard.view", "reports.view",
        },
        "confidential": set(),
    },
    "BUSINESS_OWNER": {
        "short": "BO",
        "scope": "COMPANY",
        "record_scope": "all",
        "permissions": {
            "dashboard.view", "crm.view", "sales.view", "sales.approve", "sales.reject", "sales.export",
            "purchasing.view", "purchasing.approve", "purchasing.reject", "purchasing.export",
            "pos.view", "inventory.view", "wms.view", "warehouse.view", "accounting.view", "accounting.export",
            "receivables.view", "payables.view", "cash.view",
            "hr.view", "payroll.view", "payroll.approve", "payroll.reject", "expenses.view",
            "expenses.approve", "expenses.reject", "fixed_assets.view", "assets.view", "mfg.view", "projects.view",
            "approvals.view", "approvals.decide", "workflow.view", "workflow.approve", "reports.view", "reports.export",
        },
        "confidential": {"confidential.salary", "confidential.cost", "confidential.pii"},
    },
    "GENERAL_MANAGER": {
        "short": "GM",
        "scope": "COMPANY",
        "record_scope": "all",
        "permissions": {
            "dashboard.view", "crm.view", "sales.view", "sales.approve", "sales.reject", "sales.export",
            "purchasing.view", "purchasing.approve", "purchasing.reject", "purchasing.export",
            "pos.view", "inventory.view", "wms.view", "warehouse.view", "accounting.view", "accounting.export",
            "receivables.view", "payables.view", "cash.view",
            "hr.view", "hr.approve", "payroll.view", "payroll.approve", "expenses.view",
            "expenses.approve", "expenses.reject", "approvals.view", "approvals.decide", "workflow.*",
            "reports.view", "reports.export", "mfg.view", "projects.view", "fixed_assets.view", "assets.view",
        },
        "confidential": {"confidential.cost", "confidential.salary"},
    },
    "BRANCH_MANAGER": {
        "short": "BM",
        "scope": "BRANCH",
        "record_scope": "team",
        "permissions": {
            "dashboard.view", "crm.view", "sales.view", "sales.approve", "sales.reject", "sales.export",
            "pos.view", "pos.override", "purchasing.view", "purchasing.approve", "purchasing.reject",
            "inventory.view", "wms.view", "warehouse.view", "hr.view", "hr.approve", "expenses.view", "expenses.approve",
            "approvals.view", "approvals.decide", "workflow.*", "reports.view", "reports.export",
        },
        "confidential": {"confidential.cost"},
    },
    "FINANCE_MANAGER": {
        "short": "FM",
        "scope": "COMPANY",
        "record_scope": "all",
        "permissions": {
            "dashboard.view", "org.period", "mdm.view", "mdm.create", "mdm.update", "master.*", "crm.view",
            "sales.view", "sales.create", "sales.update", "sales.approve", "sales.post", "sales.export",
            "purchasing.view", "purchasing.create", "purchasing.update", "purchasing.approve", "purchasing.post", "purchasing.override_match",
            "inventory.view", "accounting.*", "ar.*", "ap.*", "receivables.*", "payables.*", "banking.*", "cash.*",
            "payroll.view", "payroll.approve", "payroll.post", "expenses.*", "fixed_assets.*", "assets.*",
            "approvals.view", "approvals.decide", "workflow.*", "reports.*",
        },
        "confidential": {"confidential.salary", "confidential.cost", "confidential.pii"},
    },
    "ACCOUNTANT": {
        "short": "AC",
        "scope": "COMPANY",
        "record_scope": "all",
        "permissions": {
            "dashboard.view", "mdm.view", "master.view", "crm.view", "sales.view", "sales.create", "sales.update",
            "sales.post", "sales.export", "purchasing.view", "purchasing.create", "purchasing.post",
            "inventory.view", "accounting.view", "accounting.create", "accounting.update", "accounting.delete",
            "accounting.post", "accounting.reverse", "accounting.export", "ar.*", "ap.*", "receivables.*", "payables.*", "banking.*", "cash.*",
            "expenses.view", "expenses.create", "expenses.post", "fixed_assets.view", "fixed_assets.create", "fixed_assets.post",
            "assets.view", "assets.create", "assets.post", "reports.view", "reports.export",
        },
        "confidential": {"confidential.cost"},
    },
    "AUDITOR": {
        "short": "AU",
        "scope": "COMPANY",
        "record_scope": "all",
        "permissions": {
            "dashboard.view", "org.view", "mdm.view", "master.view", "crm.view", "sales.view", "purchasing.view",
            "pos.view", "inventory.view", "wms.view", "warehouse.view", "accounting.view", "ar.view", "ap.view",
            "receivables.view", "payables.view", "banking.view", "cash.view",
            "hr.view", "payroll.view", "expenses.view", "fixed_assets.view", "assets.view", "mfg.view", "projects.view",
            "system.audit_logs", "iam.audit_logs", "reports.view", "reports.export",
        },
        "confidential": {"confidential.salary", "confidential.cost", "confidential.pii"},
    },
    "SALES_MANAGER": {
        "short": "SM",
        "scope": "BRANCH",
        "record_scope": "team",
        "permissions": {
            "dashboard.view", "mdm.view", "master.view", "crm.*", "sales.*", "inventory.view", "reports.view", "reports.export",
            "approvals.view", "approvals.decide", "workflow.view", "workflow.approve",
        },
        "confidential": {"confidential.cost"},
    },
    "SALES_OFFICER": {
        "short": "SO",
        "scope": "OWN",
        "record_scope": "own",
        "permissions": {
            "dashboard.view", "mdm.view", "master.view", "crm.view", "crm.create", "crm.update",
            "sales.view", "sales.create", "sales.update", "sales.delete", "sales.export", "inventory.view",
        },
        "confidential": set(),
    },
    "PURCHASING_MANAGER": {
        "short": "PM",
        "scope": "BRANCH",
        "record_scope": "team",
        "permissions": {
            "dashboard.view", "mdm.view", "master.view", "purchasing.*", "inventory.view", "approvals.view", "approvals.decide",
            "workflow.view", "workflow.approve", "reports.view", "reports.export",
        },
        "confidential": {"confidential.cost"},
    },
    "PURCHASING_OFFICER": {
        "short": "PO",
        "scope": "OWN",
        "record_scope": "own",
        "permissions": {
            "dashboard.view", "mdm.view", "master.view", "purchasing.view", "purchasing.create", "purchasing.update",
            "purchasing.delete", "purchasing.export", "inventory.view",
        },
        "confidential": {"confidential.cost"},
    },
    "INVENTORY_MANAGER": {
        "short": "IM",
        "scope": "COMPANY",
        "record_scope": "all",
        "permissions": {
            "dashboard.view", "mdm.*", "master.*", "inventory.*", "wms.*", "warehouse.*", "purchasing.view", "sales.view",
            "approvals.view", "approvals.decide", "workflow.view", "workflow.approve", "reports.view", "reports.export",
        },
        "confidential": {"confidential.cost"},
    },
    "WAREHOUSE_STAFF": {
        "short": "WS",
        "scope": "BRANCH",
        "record_scope": "team",
        "permissions": {
            "mdm.view", "master.view", "inventory.view", "inventory.create", "wms.view", "wms.create", "wms.update",
            "warehouse.view", "warehouse.create", "warehouse.update",
            "purchasing.view", "purchasing.receive", "sales.view", "sales.deliver",
        },
        "confidential": set(),
    },
    "CASHIER": {
        "short": "CS",
        "scope": "BRANCH",
        "record_scope": "own",
        "permissions": {"mdm.view", "master.view", "crm.view", "crm.create", "pos.view", "pos.create", "pos.update", "pos.post"},
        "confidential": set(),
    },
    "HR_MANAGER": {
        "short": "HM",
        "scope": "COMPANY",
        "record_scope": "all",
        "permissions": {
            "dashboard.view", "hr.*", "payroll.view", "expenses.view", "expenses.approve",
            "approvals.view", "approvals.decide", "workflow.view", "workflow.approve", "reports.view", "reports.export",
        },
        "confidential": {"confidential.salary", "confidential.pii"},
    },
    "PAYROLL_OFFICER": {
        "short": "PY",
        "scope": "COMPANY",
        "record_scope": "all",
        "permissions": {
            "dashboard.view", "hr.view", "payroll.view", "payroll.create", "payroll.update",
            "payroll.post", "payroll.export", "reports.view", "reports.export",
        },
        "confidential": {"confidential.salary", "confidential.pii"},
    },
    "PROJECT_MANAGER": {
        "short": "PJ",
        "scope": "DEPARTMENT",
        "record_scope": "team",
        "permissions": {
            "dashboard.view", "projects.*", "expenses.view", "expenses.approve",
            "approvals.view", "approvals.decide", "workflow.view", "workflow.approve", "reports.view", "reports.export",
        },
        "confidential": set(),
    },
    "PRODUCTION_MANAGER": {
        "short": "PR",
        "scope": "BRANCH",
        "record_scope": "team",
        "permissions": {
            "dashboard.view", "mdm.view", "master.view", "inventory.view", "wms.view", "warehouse.view", "mfg.*",
            "approvals.view", "approvals.decide", "workflow.view", "workflow.approve", "reports.view", "reports.export",
        },
        "confidential": {"confidential.cost"},
    },
    "EMPLOYEE": {
        "short": "EM",
        "scope": "OWN",
        "record_scope": "own",
        "permissions": {"hr.self", "expenses.view", "expenses.create", "projects.timesheet", "docs.view"},
        "confidential": set(),
    },
    "APPROVER": {
        "short": "AP",
        "scope": "BRANCH",
        "record_scope": "team",
        "permissions": {"approvals.view", "approvals.decide", "workflow.view", "workflow.approve", "dashboard.view"},
        "confidential": set(),
    },
    "READ_ONLY": {
        "short": "RO",
        "scope": "COMPANY",
        "record_scope": "all",
        "permissions": {
            "dashboard.view", "org.view", "mdm.view", "master.view", "crm.view", "sales.view", "purchasing.view",
            "inventory.view", "wms.view", "warehouse.view", "accounting.view", "receivables.view", "payables.view", "cash.view",
            "reports.view",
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
    tenant_id: Optional[UUID] = None
    record_scope: str = "all"
    mfa_enabled: bool = False
    _extra_meta: dict[str, Any] = field(default_factory=dict)


def normalize_role_code(role_code: str) -> str:
    up = role_code.strip().upper()
    return ROLE_SHORT_CODES.get(up, PORTAL_ROLE_SHORT_CODES.get(up, up))


def get_role_spec(role_code: str) -> Optional[dict[str, Any]]:
    canonical = normalize_role_code(role_code)
    return ROLE_MATRIX.get(canonical) or PORTAL_ROLE_MATRIX.get(canonical)


def expand_role_permissions(roles: Iterable[str]) -> tuple[set[str], set[str]]:
    perms: set[str] = set()
    conf: set[str] = set()
    for role in roles:
        spec = get_role_spec(role)
        if spec:
            perms |= spec["permissions"]
            conf |= spec["confidential"]
    # Expand matching SRS 616/617 <mod>.<res>:<letter> permission codes
    expanded_srs = {code for code in SRS_PERMISSION_CODES if has_permission(perms, code)}
    return perms | expanded_srs, conf


def role_requires_mfa(roles: Iterable[str], perms: set[str]) -> bool:
    """SRS M02 / Section 16: Mandatory MFA for SA, CA, FM, PY or any role holding post/approve on financial modules."""
    for r in roles:
        if normalize_role_code(r) in MANDATORY_MFA_ROLES:
            return True
    fin_prefixes = ("accounting", "ar", "ap", "receivables", "payables", "banking", "cash", "payroll", "fixed_assets", "assets", "gl", "pay", "csh", "fa")
    for p in perms:
        mod = p.split(".")[0]
        if mod in fin_prefixes and (p.endswith(".post") or p.endswith(".approve") or p.endswith(".*") or p.endswith(":P") or p.endswith(":A")):
            return True
    return False


def _normalize_perm_candidates(required: str) -> list[str]:
    """Accept both 'sales.view' and SRS 'sal.orders:V' syntax transparently."""
    candidates = [required]
    if ":" in required:
        left, letter = required.split(":", 1)
        action = SRS_ACTION_ALIASES.get(letter.upper(), letter.lower())
        mod = left.split(".")[0]
        candidates.append(f"{left}.{action}")
        candidates.append(f"{mod}.{action}")
        candidates.append(f"{mod}.*")
        for alias_mod in SRS_MODULE_ALIASES.get(mod, ()):
            candidates.append(f"{alias_mod}.{action}")
            candidates.append(f"{alias_mod}.*")
            if action in ("reverse", "execute", "manage") and mod not in ("iam", "adm"):
                candidates.append(f"{alias_mod}.post")
    elif "." in required:
        mod, action = required.split(".", 1)
        letter = ACTION_TO_SRS_LETTER.get(action.lower())
        if letter:
            candidates.append(f"{mod}.*:{letter}")
        candidates.append(f"{mod}.*")
        srs_mod = INTERNAL_TO_SRS_MODULE.get(mod)
        if srs_mod:
            candidates.append(f"{srs_mod}.{action}")
            candidates.append(f"{srs_mod}.*")
    return candidates


def has_permission(user_permissions: set[str], required: str) -> bool:
    if "*" in user_permissions:
        return True
    for cand in _normalize_perm_candidates(required):
        if cand in user_permissions:
            return True
        if ":" in cand:
            mod = cand.split(".")[0]
            letter = cand.split(":", 1)[1].upper()
            action = SRS_ACTION_ALIASES.get(letter)
            if action and (f"{mod}.{action}" in user_permissions or f"{mod}.*" in user_permissions):
                return True
    return False


def enforce_permission(ctx: CurrentUserContext, required: str) -> None:
    if ctx.is_super_admin and required.startswith(("system.", "auth.", "iam.", "org.", "platform.", "dashboard.", "reports.")):
        return
    if not has_permission(ctx.permissions, required):
        raise forbidden(f"Missing required permission: {required}")


def enforce_company_scope(ctx: CurrentUserContext, record_company_id: UUID, hide_as_not_found: bool = False) -> None:
    if not ctx.is_super_admin and ctx.company_id != record_company_id:
        if hide_as_not_found:
            raise not_found("Record")
        raise forbidden("Cross-company access denied (BR-001)")


def enforce_branch_scope(ctx: CurrentUserContext, record_branch_id: Optional[UUID]) -> None:
    if record_branch_id is None:
        return
    if ctx.is_super_admin or "COMPANY" in {ROLE_MATRIX.get(normalize_role_code(r), {}).get("scope") for r in ctx.roles}:
        return
    if ctx.branch_ids and record_branch_id not in ctx.branch_ids:
        raise forbidden("Cross-branch access denied (BR-001)")


def enforce_sod(created_by: Optional[UUID], actor_id: UUID, action: str = "approve") -> None:
    """BR-026 / FR-146: Strict Segregation of Duties — creator cannot approve own document."""
    if created_by is not None and created_by == actor_id:
        raise forbidden(f"Segregation of Duties violation: creator cannot {action} their own document (BR-026)")


def enforce_row_version(entity: Any, expected_row_version: Optional[int], entity_name: str = "Record") -> None:
    """SRS Section 10 / Concurrency: Return 409 STALE_VERSION on optimistic concurrency mismatch."""
    if expected_row_version is None:
        return
    actual = getattr(entity, "row_version", getattr(entity, "version", 1))
    if actual != expected_row_version:
        raise stale_version(entity_name, expected_row_version, actual)


def mask_confidential_fields(
    data: dict[str, Any],
    ctx: CurrentUserContext,
    salary_fields: tuple[str, ...] = ("base_salary", "base_salary_usd", "gross_pay", "gross_khr", "net_pay_base", "net_pay_khr"),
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
