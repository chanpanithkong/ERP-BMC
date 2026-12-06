'use client';

import React, { useEffect, useMemo, useState } from 'react';
import {
  Check,
  Eye,
  Grid3X3,
  List,
  RotateCcw,
  Save,
  Search,
  ShieldCheck,
  SlidersHorizontal,
} from 'lucide-react';
import { Badge, Button, Input, Section, Tooltip } from '@/components/ui/primitives';
import { useLocale } from 'next-intl';
import { cn } from '@/lib/utils';

export interface RbacRolePerm {
  module: string;
  can_view: boolean;
  can_create: boolean;
  can_update: boolean;
  can_delete: boolean;
  can_approve: boolean;
  can_cancel: boolean;
  can_export: boolean;
  can_manage: boolean;
}

export interface RbacRoleRow {
  id: string;
  code: string;
  short_code?: string;
  name_en: string;
  name_km?: string;
  scope?: string;
  record_scope?: string;
  raw_count?: number;
  permissions: RbacRolePerm[];
}

type DomainCategory = 'ALL' | 'Commercial' | 'SupplyChain' | 'Finance' | 'Workforce' | 'Governance';
type RbacViewMode = 'matrix' | 'editor' | 'directory';

interface ModuleMeta {
  label: string;
  domain: Exclude<DomainCategory, 'ALL'>;
}

export const ERP_MODULE_META: Record<string, ModuleMeta> = {
  dashboard: { label: 'Executive Dashboard & KPIs (M01)', domain: 'Commercial' },
  crm: { label: 'CRM Leads, Opportunities & Quotes (M05)', domain: 'Commercial' },
  sales: { label: 'Sales Orders, Deliveries & Invoices (M06)', domain: 'Commercial' },
  pos: { label: 'POS Shifts, Counter Sales & KHQR (M08)', domain: 'Commercial' },
  projects: { label: 'Projects, WBS Tasks & Billing (M12)', domain: 'Commercial' },
  purchasing: { label: 'Purchasing PR / RFQ / PO / GRN (M07)', domain: 'SupplyChain' },
  inventory: { label: 'Inventory Valuation & Stock Moves (M09)', domain: 'SupplyChain' },
  wms: { label: 'Warehouse Bins, Picking & Counts (M10)', domain: 'SupplyChain' },
  manufacturing: { label: 'Manufacturing BOM, WO & MRP (M11)', domain: 'SupplyChain' },
  mdm: { label: 'Master Data Items, Partners & FX (M04)', domain: 'SupplyChain' },
  accounting: { label: 'General Ledger, Journals & Close (M13)', domain: 'Finance' },
  ar: { label: 'Accounts Receivable & Receipts (M14)', domain: 'Finance' },
  ap: { label: 'Accounts Payable & Vendor Bills (M15)', domain: 'Finance' },
  bank: { label: 'Cash, Banking & Reconciliation (M16)', domain: 'Finance' },
  assets: { label: 'Fixed Assets & Depreciation (M19)', domain: 'Finance' },
  expenses: { label: 'Employee Expenses & Budgets (M20)', domain: 'Finance' },
  reports: { label: 'Financial & Ops Reports — 32 (M22)', domain: 'Finance' },
  hr: { label: 'HR Employees, Attendance & Leave (M17)', domain: 'Workforce' },
  payroll: { label: 'Payroll Runs, Payslips & ToS Tax (M18)', domain: 'Workforce' },
  approvals: { label: 'Multi-Step Approval Workflows (M21)', domain: 'Governance' },
  documents: { label: 'Documents, PDFs & Notifications (M23)', domain: 'Governance' },
  org: { label: 'Organization Companies & Branches (M03)', domain: 'Governance' },
  iam: { label: 'Users, 22 Roles & 617 Permissions (M02)', domain: 'Governance' },
  system: { label: 'System Admin, Audit Chain & Backups (M24)', domain: 'Governance' },
};

const DOMAIN_ORDER: Exclude<DomainCategory, 'ALL'>[] = [
  'Commercial',
  'SupplyChain',
  'Finance',
  'Workforce',
  'Governance',
];

const DOMAIN_LABEL: Record<DomainCategory, { en: string; km: string }> = {
  ALL: { en: 'All Modules', km: 'ម៉ូឌុលទាំងអស់' },
  Commercial: { en: 'Commercial & POS', km: 'ពាណិជ្ជកម្ម និង POS' },
  SupplyChain: { en: 'Supply Chain & WMS', km: 'ខ្សែសង្វាក់ផ្គត់ផ្គង់ និង WMS' },
  Finance: { en: 'Finance & Accounting', km: 'ហិរញ្ញវត្ថុ និងគណនេយ្យ' },
  Workforce: { en: 'HR & Payroll', km: 'ធនធានមនុស្ស និងប្រាក់បៀវត្សរ៍' },
  Governance: { en: 'IAM & Governance', km: 'សិទ្ធិ និងអភិបាលកិច្ច' },
};

const ROLE_ORDER: Record<string, number> = {
  SUPER_ADMIN: 1,
  COMPANY_ADMIN: 2,
  BUSINESS_OWNER: 3,
  GENERAL_MANAGER: 4,
  BRANCH_MANAGER: 5,
  FINANCE_MANAGER: 6,
  ACCOUNTANT: 7,
  AUDITOR: 8,
  SALES_MANAGER: 9,
  SALES_OFFICER: 10,
  PURCHASING_MANAGER: 11,
  PURCHASING_OFFICER: 12,
  INVENTORY_MANAGER: 13,
  WAREHOUSE_STAFF: 14,
  CASHIER: 15,
  HR_MANAGER: 16,
  PAYROLL_OFFICER: 17,
  PROJECT_MANAGER: 18,
  PRODUCTION_MANAGER: 19,
  APPROVER: 20,
  EMPLOYEE: 21,
  READ_ONLY: 22,
};

const ROLE_NAMES: Record<string, { en: string; km: string }> = {
  SUPER_ADMIN: { en: 'Super Administrator', km: 'អ្នកគ្រប់គ្រងជាន់ខ្ពស់បំផុត' },
  COMPANY_ADMIN: { en: 'Company Administrator', km: 'អ្នកគ្រប់គ្រងក្រុមហ៊ុន' },
  BUSINESS_OWNER: { en: 'Business Owner / Executive', km: 'ម្ចាស់អាជីវកម្ម / នាយកប្រតិបត្តិ' },
  GENERAL_MANAGER: { en: 'General Manager', km: 'អគ្គនាយកគ្រប់គ្រងទូទៅ' },
  BRANCH_MANAGER: { en: 'Branch Manager', km: 'ប្រធានសាខា' },
  FINANCE_MANAGER: { en: 'Finance Manager / CFO', km: 'ប្រធានហិរញ្ញវត្ថុ' },
  ACCOUNTANT: { en: 'General Accountant', km: 'គណនេយ្យករ' },
  AUDITOR: { en: 'Internal / External Auditor', km: 'សវនករ' },
  SALES_MANAGER: { en: 'Sales Manager', km: 'ប្រធានផ្នែកលក់' },
  SALES_OFFICER: { en: 'Sales Officer', km: 'មន្ត្រីផ្នែកលក់' },
  PURCHASING_MANAGER: { en: 'Purchasing Manager', km: 'ប្រធានផ្នែកបញ្ជាទិញ' },
  PURCHASING_OFFICER: { en: 'Purchasing Officer', km: 'មន្ត្រីបញ្ជាទិញ' },
  INVENTORY_MANAGER: { en: 'Inventory Manager', km: 'ប្រធានគ្រប់គ្រងស្តុក' },
  WAREHOUSE_STAFF: { en: 'Warehouse Staff', km: 'បុគ្គលិកឃ្លាំង' },
  CASHIER: { en: 'POS Cashier', km: 'បេឡាករ POS' },
  HR_MANAGER: { en: 'HR Manager', km: 'ប្រធានធនធានមនុស្ស' },
  PAYROLL_OFFICER: { en: 'Payroll Officer', km: 'មន្ត្រីបៀវត្សរ៍' },
  PROJECT_MANAGER: { en: 'Project Manager', km: 'ប្រធានគម្រោង' },
  PRODUCTION_MANAGER: { en: 'Production Manager', km: 'ប្រធានផលិតកម្ម' },
  APPROVER: { en: 'Department Approver', km: 'អ្នកអនុម័តឯកសារ' },
  EMPLOYEE: { en: 'Self-Service Employee', km: 'បុគ្គលិកទូទៅ' },
  READ_ONLY: { en: 'Read-Only Observer', km: 'អ្នកមើលទិន្នន័យប៉ុណ្ណោះ' },
};

const FLAG_COLS: {
  key: keyof Omit<RbacRolePerm, 'module'>;
  short: string;
  label: string;
}[] = [
  { key: 'can_view', short: 'V', label: 'View' },
  { key: 'can_create', short: 'C', label: 'Create' },
  { key: 'can_update', short: 'U', label: 'Update' },
  { key: 'can_delete', short: 'D', label: 'Delete' },
  { key: 'can_approve', short: 'A', label: 'Approve' },
  { key: 'can_cancel', short: 'X', label: 'Cancel' },
  { key: 'can_export', short: 'E', label: 'Export' },
  { key: 'can_manage', short: 'M', label: 'Manage' },
];

type AccessTier = 'manage' | 'approve' | 'write' | 'view' | 'none';

function getAccessTier(p?: RbacRolePerm): AccessTier {
  if (!p) return 'none';
  if (p.can_manage) return 'manage';
  if (p.can_approve) return 'approve';
  if (p.can_create || p.can_update || p.can_delete || p.can_cancel) return 'write';
  if (p.can_view || p.can_export) return 'view';
  return 'none';
}

function activeFlagLabels(p?: RbacRolePerm): string[] {
  if (!p) return [];
  return FLAG_COLS.filter((f) => Boolean(p[f.key])).map((f) => f.label);
}

const TIER_STYLES: Record<AccessTier, { code: string; label: string; cellClass: string }> = {
  manage: {
    code: 'M',
    label: 'Full Manage',
    cellClass: 'border-primary/35 bg-primary text-primary-foreground shadow-sm',
  },
  approve: {
    code: 'A',
    label: 'Approve / Post',
    cellClass: 'border-warning/35 bg-warning-soft text-warning',
  },
  write: {
    code: 'W',
    label: 'Create / Edit',
    cellClass: 'border-info/30 bg-info-soft text-info',
  },
  view: {
    code: 'V',
    label: 'View / Export',
    cellClass: 'border-border bg-secondary text-secondary-foreground',
  },
  none: {
    code: '—',
    label: 'Restricted',
    cellClass: 'border-transparent bg-transparent text-muted-foreground/40',
  },
};

/* Aligned 1:1 with backend/app/core/rbac.py SRS_MODULE_ALIASES */
const MODULE_ALIASES: Record<string, string[]> = {
  dashboard: ['dashboard', 'dsh'],
  crm: ['crm'],
  sales: ['sales', 'sal'],
  pos: ['pos'],
  projects: ['projects', 'prj'],
  purchasing: ['purchasing', 'pur'],
  inventory: ['inventory', 'inv'],
  wms: ['wms', 'warehouse'],
  manufacturing: ['manufacturing', 'mfg'],
  mdm: ['mdm', 'master', 'items', 'partners'],
  accounting: ['accounting', 'gl', 'acc'],
  ar: ['receivables', 'ar'],
  ap: ['payables', 'ap'],
  bank: ['cash', 'banking', 'csh'],
  assets: ['fixed_assets', 'assets', 'fa'],
  expenses: ['expenses', 'exp'],
  reports: ['reports', 'rpt'],
  hr: ['hr'],
  payroll: ['payroll', 'pay'],
  approvals: ['approvals', 'workflow', 'wf'],
  documents: ['docs', 'ntf', 'notifications', 'documents'],
  org: ['org', 'company', 'branches'],
  iam: ['iam', 'auth'],
  system: ['system', 'platform', 'adm', 'admin'],
};

export function buildRoleRowFromApi(
  raw: {
    code: string;
    short_code?: string;
    scope?: string;
    record_scope?: string;
    permissions?: string[];
  },
  overridePerms?: RbacRolePerm[]
): RbacRoleRow {
  const permList = raw.permissions ?? [];
  const isGlobalWildcard = permList.includes('*') || raw.code === 'SUPER_ADMIN';
  const overrideMap = new Map((overridePerms ?? []).map((p) => [p.module, p]));

  const permissions: RbacRolePerm[] = Object.keys(ERP_MODULE_META).map((mod) => {
    if (overrideMap.has(mod)) {
      return overrideMap.get(mod)!;
    }
    if (isGlobalWildcard) {
      return {
        module: mod,
        can_view: true,
        can_create: true,
        can_update: true,
        can_delete: true,
        can_approve: true,
        can_cancel: true,
        can_export: true,
        can_manage: true,
      };
    }

    const prefixes = MODULE_ALIASES[mod] ?? [mod];
    const matching = permList.filter((code) =>
      prefixes.some((px) => code === px || code.startsWith(`${px}.`) || code.startsWith(`${px}:`))
    );
    const hasModuleWildcard = matching.some((code) => code.endsWith('.*') || code.endsWith(':*'));

    const hasAction = (actions: string[]) =>
      matching.some((code) => {
        const upper = code.toUpperCase();
        return actions.some(
          (act) =>
            upper.endsWith(`:${act}`) ||
            code.endsWith(`.${act.toLowerCase()}`) ||
            code.includes(`.${act.toLowerCase()}_`)
        );
      });

    const can_manage = hasModuleWildcard || hasAction(['M', 'MANAGE', 'CLOSE', 'LOCK', 'ADMIN']);
    const can_approve = can_manage || hasAction(['A', 'P', 'APPROVE', 'POST', 'CONFIRM', 'RELEASE']);
    const can_create = can_manage || hasAction(['C', 'CREATE', 'ISSUE', 'RUN', 'SUBMIT']);
    const can_update = can_manage || hasAction(['U', 'UPDATE', 'EDIT', 'CONVERT', 'ASSIGN']);
    const can_delete = can_manage || hasAction(['D', 'DELETE']);
    const can_cancel = can_manage || hasAction(['R', 'J', 'CANCEL', 'VOID', 'REVERSE', 'REJECT']);
    const can_export = can_manage || hasAction(['X', 'E', 'EXPORT', 'PRINT', 'EXECUTE']);
    const can_view =
      can_manage ||
      can_approve ||
      can_create ||
      can_update ||
      matching.length > 0 ||
      hasAction(['V', 'VIEW', 'AUDIT_LOGS']);

    return {
      module: mod,
      can_view,
      can_create,
      can_update,
      can_delete,
      can_approve,
      can_cancel,
      can_export,
      can_manage,
    };
  });

  const meta = ROLE_NAMES[raw.code];
  return {
    id: raw.code,
    code: raw.code,
    short_code: raw.short_code || raw.code.slice(0, 4),
    name_en: meta?.en || raw.code.replaceAll('_', ' '),
    name_km: meta?.km,
    scope: raw.scope,
    record_scope: raw.record_scope,
    raw_count: isGlobalWildcard ? 617 : permList.length,
    permissions,
  };
}

function getModuleMeta(mod: string): ModuleMeta {
  return (
    ERP_MODULE_META[mod] ?? {
      label: mod.replaceAll('_', ' ').replace(/\b\w/g, (c) => c.toUpperCase()),
      domain: 'Governance',
    }
  );
}

export function RbacMatrixPanel({
  roles,
  canManage,
  onSavePermissions,
}: {
  roles: RbacRoleRow[];
  canManage: boolean;
  onSavePermissions: (roleCode: string, permissions: RbacRolePerm[]) => Promise<void>;
}) {
  const isKm = useLocale() === 'km';
  const [viewMode, setViewMode] = useState<RbacViewMode>('matrix');
  const [domainFilter, setDomainFilter] = useState<DomainCategory>('ALL');
  const [query, setQuery] = useState('');
  const [selectedRoleId, setSelectedRoleId] = useState<string>('');
  const [draftPerms, setDraftPerms] = useState<RbacRolePerm[]>([]);
  const [saving, setSaving] = useState(false);

  const orderedRoles = useMemo(
    () =>
      [...roles].sort((a, b) => {
        const ra = ROLE_ORDER[a.code] ?? 99;
        const rb = ROLE_ORDER[b.code] ?? 99;
        return ra !== rb ? ra - rb : a.code.localeCompare(b.code);
      }),
    [roles]
  );

  const allModules = useMemo(() => Object.keys(ERP_MODULE_META), []);

  const filteredModules = useMemo(() => {
    const q = query.trim().toLowerCase();
    return allModules.filter((mod) => {
      const meta = getModuleMeta(mod);
      if (domainFilter !== 'ALL' && meta.domain !== domainFilter) return false;
      if (!q) return true;
      return (
        mod.toLowerCase().includes(q) ||
        meta.label.toLowerCase().includes(q) ||
        meta.domain.toLowerCase().includes(q)
      );
    });
  }, [allModules, domainFilter, query]);

  const activeRole = useMemo(
    () => orderedRoles.find((r) => r.id === selectedRoleId) ?? orderedRoles[0] ?? null,
    [orderedRoles, selectedRoleId]
  );

  useEffect(() => {
    if (!selectedRoleId && orderedRoles.length > 0) {
      setSelectedRoleId(orderedRoles[0].id);
    }
  }, [orderedRoles, selectedRoleId]);

  useEffect(() => {
    if (!activeRole) {
      setDraftPerms([]);
      return;
    }
    const map = new Map(activeRole.permissions.map((p) => [p.module, { ...p }]));
    setDraftPerms(
      allModules.map(
        (mod) =>
          map.get(mod) ?? {
            module: mod,
            can_view: false,
            can_create: false,
            can_update: false,
            can_delete: false,
            can_approve: false,
            can_cancel: false,
            can_export: false,
            can_manage: false,
          }
      )
    );
  }, [activeRole, allModules]);

  const isDirty = useMemo(() => {
    if (!activeRole) return false;
    const origMap = new Map(activeRole.permissions.map((p) => [p.module, p]));
    return draftPerms.some((cur) => {
      const orig = origMap.get(cur.module);
      return FLAG_COLS.some((f) => Boolean(cur[f.key]) !== Boolean(orig?.[f.key]));
    });
  }, [activeRole, draftPerms]);

  const openRoleEditor = (roleId: string) => {
    setSelectedRoleId(roleId);
    setViewMode('editor');
  };

  const applyPreset = (mod: string, preset: 'none' | 'view' | 'edit' | 'full') => {
    setDraftPerms((prev) =>
      prev.map((row) => {
        if (row.module !== mod) return row;
        if (preset === 'none') {
          return {
            module: mod,
            can_view: false,
            can_create: false,
            can_update: false,
            can_delete: false,
            can_approve: false,
            can_cancel: false,
            can_export: false,
            can_manage: false,
          };
        }
        if (preset === 'view') {
          return {
            module: mod,
            can_view: true,
            can_create: false,
            can_update: false,
            can_delete: false,
            can_approve: false,
            can_cancel: false,
            can_export: true,
            can_manage: false,
          };
        }
        if (preset === 'edit') {
          return {
            module: mod,
            can_view: true,
            can_create: true,
            can_update: true,
            can_delete: false,
            can_approve: false,
            can_cancel: false,
            can_export: true,
            can_manage: false,
          };
        }
        return {
          module: mod,
          can_view: true,
          can_create: true,
          can_update: true,
          can_delete: true,
          can_approve: true,
          can_cancel: true,
          can_export: true,
          can_manage: true,
        };
      })
    );
  };

  const toggleFlag = (mod: string, field: (typeof FLAG_COLS)[number]['key']) => {
    if (!canManage) return;
    setDraftPerms((prev) =>
      prev.map((row) => (row.module === mod ? { ...row, [field]: !row[field] } : row))
    );
  };

  const handleSave = async () => {
    if (!activeRole || !canManage) return;
    setSaving(true);
    try {
      await onSavePermissions(activeRole.code, draftPerms);
    } finally {
      setSaving(false);
    }
  };

  const resetDraft = () => {
    if (!activeRole) return;
    setDraftPerms(activeRole.permissions.map((p) => ({ ...p })));
  };

  const draftStats = useMemo(() => {
    let manage = 0;
    let approve = 0;
    let write = 0;
    let view = 0;
    for (const p of draftPerms) {
      const tier = getAccessTier(p);
      if (tier === 'manage') manage++;
      else if (tier === 'approve') approve++;
      else if (tier === 'write') write++;
      else if (tier === 'view') view++;
    }
    return { manage, approve, write, view };
  }, [draftPerms]);

  return (
    <Section
      title={isKm ? 'តារាងសិទ្ធិប្រើប្រាស់សហគ្រាស (RBAC Matrix)' : 'Enterprise RBAC Capability Matrix'}
      description={
        isKm
          ? `តួនាទី ${orderedRoles.length} × ម៉ូឌុល ${allModules.length} (សិទ្ធិ ៦១៧ កូដ)`
          : `${orderedRoles.length} SRS v1.0 roles × ${allModules.length} functional ERP modules (617 granular permission codes)`
      }
      flush
      actions={
        <div className="flex flex-wrap items-center gap-2">
          {viewMode !== 'directory' && (
            <div className="relative w-48">
              <Search className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" />
              <Input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder={isKm ? 'ស្វែងរកម៉ូឌុល...' : 'Filter modules...'}
                className="h-8 pl-8 text-xs"
              />
            </div>
          )}
          <div className="inline-flex rounded-lg border border-border bg-muted/40 p-0.5 text-xs font-medium">
            {(
              [
                { id: 'matrix', label: isKm ? 'តារាងម៉ាទ្រីស' : 'Matrix Grid', icon: Grid3X3 },
                { id: 'editor', label: isKm ? 'កែប្រែតួនាទី' : 'Role Editor', icon: SlidersHorizontal },
                { id: 'directory', label: isKm ? 'បញ្ជីតួនាទី' : 'Directory', icon: List },
              ] as const
            ).map((m) => {
              const Icon = m.icon;
              const active = viewMode === m.id;
              return (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => setViewMode(m.id)}
                  className={cn(
                    'inline-flex cursor-pointer items-center gap-1.5 rounded-md px-2.5 py-1 transition-all',
                    active ? 'bg-card text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
                  )}
                >
                  <Icon className="size-3.5" />
                  <span>{m.label}</span>
                </button>
              );
            })}
          </div>
        </div>
      }
    >
      {viewMode !== 'directory' && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border bg-muted/25 px-4 py-2.5">
          <div className="flex flex-wrap items-center gap-1">
            {(['ALL', ...DOMAIN_ORDER] as DomainCategory[]).map((dom) => (
              <button
                key={dom}
                type="button"
                onClick={() => setDomainFilter(dom)}
                className={cn(
                  'cursor-pointer rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors',
                  domainFilter === dom
                    ? 'bg-accent font-semibold text-primary'
                    : 'text-muted-foreground hover:bg-muted hover:text-foreground'
                )}
              >
                {dom === 'ALL'
                  ? isKm
                    ? `ម៉ូឌុលទាំងអស់ (${allModules.length})`
                    : `All Modules (${allModules.length})`
                  : isKm
                  ? DOMAIN_LABEL[dom].km
                  : DOMAIN_LABEL[dom].en}
              </button>
            ))}
          </div>

          {viewMode === 'matrix' && (
            <div className="flex flex-wrap items-center gap-3 text-[11px] text-muted-foreground">
              {(['manage', 'approve', 'write', 'view'] as const).map((tier) => (
                <span key={tier} className="inline-flex items-center gap-1.5">
                  <span
                    className={cn(
                      'inline-grid size-5 place-items-center rounded-md border font-mono text-[10px] font-bold',
                      TIER_STYLES[tier].cellClass
                    )}
                  >
                    {TIER_STYLES[tier].code}
                  </span>
                  <span>{TIER_STYLES[tier].label}</span>
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {viewMode === 'matrix' && (
        <div className="overflow-x-auto scrollbar-thin">
          {orderedRoles.length === 0 ? (
            <div className="px-4 py-12 text-center text-xs text-muted-foreground">
              No roles loaded or insufficient permissions to inspect RBAC roles.
            </div>
          ) : (
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-border bg-muted/40">
                  <th className="sticky left-0 z-20 min-w-[240px] border-r border-border bg-muted/95 px-4 py-3 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase backdrop-blur">
                    Module / Capability
                  </th>
                  {orderedRoles.map((r) => {
                    const activeCount = r.permissions.filter((p) => getAccessTier(p) !== 'none').length;
                    return (
                      <th key={r.id} className="min-w-[60px] px-1 py-2.5 text-center align-bottom">
                        <Tooltip
                          content={`${r.code} — ${r.name_en}${r.name_km ? ` (${r.name_km})` : ''}`}
                          side="top"
                        >
                          <button
                            type="button"
                            onClick={() => openRoleEditor(r.id)}
                            className="group inline-flex w-full cursor-pointer flex-col items-center gap-0.5 rounded-lg px-1 py-1 transition-colors hover:bg-accent/70"
                          >
                            <span className="font-mono text-[11px] font-bold text-foreground group-hover:text-primary">
                              {r.short_code || r.code.slice(0, 4)}
                            </span>
                            <span className="text-[10px] font-medium text-muted-foreground tabular">
                              {activeCount}/{allModules.length}
                            </span>
                          </button>
                        </Tooltip>
                      </th>
                    );
                  })}
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {DOMAIN_ORDER.map((domain) => {
                  const mods = filteredModules.filter((m) => getModuleMeta(m).domain === domain);
                  if (mods.length === 0) return null;
                  return (
                    <React.Fragment key={domain}>
                      <tr className="bg-muted/25">
                        <td
                          colSpan={1 + orderedRoles.length}
                          className="sticky left-0 px-4 py-1.5 text-[10px] font-bold tracking-wider text-muted-foreground uppercase"
                        >
                          {isKm ? DOMAIN_LABEL[domain].km : DOMAIN_LABEL[domain].en}
                        </td>
                      </tr>
                      {mods.map((mod) => {
                        const meta = getModuleMeta(mod);
                        return (
                          <tr key={mod} className="group transition-colors hover:bg-muted/25">
                            <td className="sticky left-0 z-10 border-r border-border bg-card px-4 py-2.5 group-hover:bg-muted/25">
                              <div className="font-medium text-foreground">{meta.label}</div>
                              <div className="font-mono text-[10px] text-muted-foreground">{mod}</div>
                            </td>
                            {orderedRoles.map((r) => {
                              const perm = r.permissions.find((p) => p.module === mod);
                              const tier = getAccessTier(perm);
                              const style = TIER_STYLES[tier];
                              const flags = activeFlagLabels(perm);
                              const tip =
                                flags.length > 0
                                  ? `${r.name_en} · ${meta.label}: ${flags.join(', ')}`
                                  : `${r.name_en} · ${meta.label}: Restricted`;
                              return (
                                <td key={r.id} className="px-1 py-2 text-center">
                                  <Tooltip content={tip} side="top">
                                    <button
                                      type="button"
                                      onClick={() => openRoleEditor(r.id)}
                                      className={cn(
                                        'inline-grid size-7 cursor-pointer place-items-center rounded-lg border font-mono text-[11px] font-bold transition-transform hover:scale-105',
                                        style.cellClass
                                      )}
                                    >
                                      {style.code}
                                    </button>
                                  </Tooltip>
                                </td>
                              );
                            })}
                          </tr>
                        );
                      })}
                    </React.Fragment>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>
      )}

      {viewMode === 'editor' && (
        <div className="grid grid-cols-1 divide-y divide-border lg:grid-cols-12 lg:divide-x lg:divide-y-0">
          <div className="max-h-[640px] space-y-1.5 overflow-y-auto p-3 scrollbar-thin lg:col-span-4 xl:col-span-3">
            <div className="px-2 pb-1 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">
              Select Role ({orderedRoles.length})
            </div>
            {orderedRoles.map((r) => {
              const selected = activeRole?.id === r.id;
              const activeCount = r.permissions.filter((p) => getAccessTier(p) !== 'none').length;
              const pct = allModules.length > 0 ? Math.round((activeCount / allModules.length) * 100) : 0;
              return (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => setSelectedRoleId(r.id)}
                  className={cn(
                    'w-full cursor-pointer rounded-xl border p-3 text-left transition-all',
                    selected
                      ? 'border-primary/40 bg-accent/60 shadow-sm'
                      : 'border-transparent hover:border-border hover:bg-muted/40'
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className={cn('font-mono text-xs font-bold', selected ? 'text-primary' : 'text-foreground')}>
                      {r.code}
                    </span>
                    <span className="font-mono text-[11px] text-muted-foreground tabular">
                      {activeCount}/{allModules.length}
                    </span>
                  </div>
                  <div className="mt-0.5 text-xs font-medium text-foreground">{r.name_en}</div>
                  {r.name_km && <div className="text-[11px] text-muted-foreground khmer-safe">{r.name_km}</div>}
                  <div className="mt-2 h-1 w-full overflow-hidden rounded-full bg-muted">
                    <div
                      className={cn('h-full rounded-full transition-all', selected ? 'bg-primary' : 'bg-primary/55')}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </button>
              );
            })}
          </div>

          <div className="flex flex-col lg:col-span-8 xl:col-span-9">
            {activeRole ? (
              <>
                <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border bg-muted/20 px-4 py-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-sm font-bold text-primary">{activeRole.code}</span>
                      <span className="text-sm font-semibold text-foreground">{activeRole.name_en}</span>
                      {activeRole.scope && <Badge tone="info">{activeRole.scope}</Badge>}
                      {isDirty && (
                        <Badge tone="warning" dot>
                          Unsaved Changes
                        </Badge>
                      )}
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-muted-foreground">
                      <span>{draftStats.manage} Manage</span>
                      <span>·</span>
                      <span>{draftStats.approve} Approve</span>
                      <span>·</span>
                      <span>{draftStats.write} Write</span>
                      <span>·</span>
                      <span>{draftStats.view} View</span>
                    </div>
                  </div>
                  {canManage && (
                    <div className="flex items-center gap-2">
                      <Button size="sm" variant="outline" onClick={resetDraft} disabled={!isDirty || saving}>
                        <RotateCcw className="size-3.5" /> Reset
                      </Button>
                      <Button size="sm" variant="default" onClick={handleSave} disabled={!isDirty || saving}>
                        <Save className="size-3.5" /> {saving ? 'Saving...' : 'Save Role Matrix'}
                      </Button>
                    </div>
                  )}
                </div>

                <div className="overflow-x-auto scrollbar-thin">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-border bg-muted/40 text-[11px] text-muted-foreground uppercase">
                        <th className="px-4 py-2.5">Module</th>
                        {FLAG_COLS.map((f) => (
                          <th key={f.key} className="px-1.5 py-2.5 text-center" title={f.label}>
                            <span className="hidden sm:inline">{f.label}</span>
                            <span className="sm:hidden">{f.short}</span>
                          </th>
                        ))}
                        {canManage && <th className="px-3 py-2.5 text-right">Quick Preset</th>}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {filteredModules.map((mod) => {
                        const row = draftPerms.find((p) => p.module === mod);
                        if (!row) return null;
                        const meta = getModuleMeta(mod);
                        const tier = getAccessTier(row);
                        return (
                          <tr key={mod} className="transition-colors hover:bg-muted/25">
                            <td className="px-4 py-2.5">
                              <div className="flex items-center gap-2">
                                <span
                                  className={cn(
                                    'inline-grid size-5 shrink-0 place-items-center rounded border font-mono text-[10px] font-bold',
                                    TIER_STYLES[tier].cellClass
                                  )}
                                >
                                  {TIER_STYLES[tier].code}
                                </span>
                                <div className="min-w-0">
                                  <div className="font-medium text-foreground">{meta.label}</div>
                                  <div className="font-mono text-[10px] text-muted-foreground">{mod}</div>
                                </div>
                              </div>
                            </td>
                            {FLAG_COLS.map((f) => {
                              const checked = Boolean(row[f.key]);
                              return (
                                <td key={f.key} className="px-1.5 py-2 text-center">
                                  <button
                                    type="button"
                                    disabled={!canManage}
                                    onClick={() => toggleFlag(mod, f.key)}
                                    aria-label={`${meta.label} ${f.label}`}
                                    aria-pressed={checked}
                                    className={cn(
                                      'inline-grid size-6 cursor-pointer place-items-center rounded-md border transition-all disabled:cursor-not-allowed disabled:opacity-60',
                                      checked
                                        ? 'border-primary bg-primary text-primary-foreground shadow-sm'
                                        : 'border-border bg-background text-transparent hover:border-primary/40'
                                    )}
                                  >
                                    <Check className="size-3.5" />
                                  </button>
                                </td>
                              );
                            })}
                            {canManage && (
                              <td className="px-3 py-2 text-right">
                                <div className="inline-flex rounded-md border border-border bg-muted/30 p-0.5 text-[10px] font-medium">
                                  {(['none', 'view', 'edit', 'full'] as const).map((preset) => (
                                    <button
                                      key={preset}
                                      type="button"
                                      onClick={() => applyPreset(mod, preset)}
                                      className="cursor-pointer rounded px-1.5 py-0.5 text-muted-foreground capitalize transition-colors hover:bg-card hover:text-foreground"
                                    >
                                      {preset}
                                    </button>
                                  ))}
                                </div>
                              </td>
                            )}
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </>
            ) : (
              <div className="px-4 py-12 text-center text-xs text-muted-foreground">No role selected.</div>
            )}
          </div>
        </div>
      )}

      {viewMode === 'directory' && (
        <div className="overflow-x-auto scrollbar-thin">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-border bg-muted/40 text-muted-foreground uppercase">
                <th className="px-4 py-3">Role Code</th>
                <th className="px-4 py-3">Title (EN / KM) & Scope</th>
                <th className="px-4 py-3">Module Coverage</th>
                <th className="px-4 py-3">Capability Breakdown</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {orderedRoles.map((r) => {
                const totalMods = allModules.length;
                const activeMods = r.permissions.filter((p) => getAccessTier(p) !== 'none');
                const manageCnt = r.permissions.filter((p) => p.can_manage).length;
                const approveCnt = r.permissions.filter((p) => p.can_approve).length;
                const writeCnt = r.permissions.filter((p) => p.can_create || p.can_update).length;
                const pct = Math.round((activeMods.length / totalMods) * 100);

                return (
                  <tr key={r.id} className="transition-colors hover:bg-muted/30">
                    <td className="px-4 py-3 font-mono font-bold text-primary">{r.code}</td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-foreground">{r.name_en}</div>
                      {r.name_km && <div className="mt-0.5 text-muted-foreground khmer-safe">{r.name_km}</div>}
                      {r.scope && <div className="mt-1 text-[11px] text-muted-foreground">Scope: {r.scope}</div>}
                    </td>
                    <td className="min-w-[170px] px-4 py-3">
                      <div className="flex items-center justify-between text-[11px] font-medium tabular">
                        <span className="text-foreground">
                          {activeMods.length} / {totalMods} modules
                        </span>
                        <span className="text-muted-foreground">{pct}%</span>
                      </div>
                      <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-muted">
                        <div className="h-full rounded-full bg-primary" style={{ width: `${pct}%` }} />
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge tone={manageCnt > 0 ? 'primary' : 'default'} dot>
                          {manageCnt} Manage
                        </Badge>
                        <Badge tone={approveCnt > 0 ? 'warning' : 'default'}>
                          {approveCnt} Approve
                        </Badge>
                        <Badge tone={writeCnt > 0 ? 'info' : 'default'}>
                          {writeCnt} Write
                        </Badge>
                        {r.raw_count != null && (
                          <Badge tone="outline">{r.raw_count} codes</Badge>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Button size="sm" variant="outline" onClick={() => openRoleEditor(r.id)}>
                        {canManage ? <ShieldCheck className="size-3.5" /> : <Eye className="size-3.5" />}
                        {canManage ? (isKm ? 'កែប្រែសិទ្ធិ' : 'Edit Matrix') : isKm ? 'ពិនិត្យ' : 'Inspect'}
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </Section>
  );
}
