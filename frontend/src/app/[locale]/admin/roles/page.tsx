'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { RefreshCw, ShieldCheck } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { ErpShell } from '@/components/ErpShell';
import { buildRoleRowFromApi, RbacMatrixPanel, RbacRolePerm } from '@/components/RbacMatrixPanel';
import { Alert, Badge, Button, PageHeader, Skeleton } from '@/components/ui/primitives';
import { apiFetch, getStoredUser } from '@/lib/api';

interface ApiRoleItem {
  code: string;
  short_code?: string;
  scope?: string;
  record_scope?: string;
  permissions?: string[];
}

interface SysSettingRow {
  key: string;
  value: Record<string, RbacRolePerm[]>;
}

export default function AdminRolesPage() {
  const locale = useLocale();
  const qc = useQueryClient();
  const [banner, setBanner] = useState<string | null>(null);
  const [errMsg, setErrMsg] = useState<string | null>(null);
  const user = typeof window !== 'undefined' ? getStoredUser() : null;
  const canManage = Boolean(
    user?.roles.includes('SUPER_ADMIN') ||
      user?.roles.includes('COMPANY_ADMIN') ||
      user?.permissions.includes('*') ||
      user?.permissions.includes('system.manage')
  );

  const rolesQuery = useQuery({
    queryKey: ['iam-roles-matrix'],
    queryFn: () => apiFetch<ApiRoleItem[]>('/iam/roles'),
  });

  const overridesQuery = useQuery({
    queryKey: ['sys-settings-rbac-overrides'],
    queryFn: async () => {
      try {
        const rows = await apiFetch<SysSettingRow[]>('/admin/settings');
        const hit = rows.find((r) => r.key === 'rbac_role_overrides');
        return hit?.value ?? {};
      } catch {
        return {} as Record<string, RbacRolePerm[]>;
      }
    },
  });

  const roleRows = (rolesQuery.data ?? []).map((r) =>
    buildRoleRowFromApi(r, overridesQuery.data?.[r.code])
  );

  const handleSavePermissions = async (roleCode: string, permissions: RbacRolePerm[]) => {
    setErrMsg(null);
    setBanner(null);
    try {
      const nextOverrides = {
        ...(overridesQuery.data ?? {}),
        [roleCode]: permissions,
      };
      await apiFetch('/admin/settings', {
        method: 'POST',
        body: JSON.stringify({
          setting_key: 'rbac_role_overrides',
          setting_value: nextOverrides,
          description: 'Granular RBAC Matrix role-module capability overrides',
        }),
      });
      await qc.invalidateQueries({ queryKey: ['sys-settings-rbac-overrides'] });
      setBanner(`Saved RBAC matrix permissions for ${roleCode}.`);
    } catch (e) {
      setErrMsg(e instanceof Error ? e.message : 'Failed to save RBAC overrides');
    }
  };

  return (
    <ErpShell>
      <PageHeader
        icon={ShieldCheck}
        title={locale === 'km' ? 'តួនាទី និងសិទ្ធិប្រើប្រាស់ (RBAC Matrix)' : 'Roles & RBAC Capability Matrix'}
        description={
          locale === 'km'
            ? 'តារាងប្រៀបធៀបសិទ្ធិប្រើប្រាស់ទាំង ២២ តួនាទី និងឧបករណ៍កែប្រែសិទ្ធិលម្អិតតាមម៉ូឌុល'
            : 'Interactive cross-role capability heatmap (22 SRS roles × 23 modules) and granular permission editor'
        }
        actions={
          <div className="flex items-center gap-2">
            <Badge tone="primary" dot>
              UI-IAM-02 · 617 Permissions
            </Badge>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                rolesQuery.refetch();
                overridesQuery.refetch();
              }}
              tooltip="Refresh roles & overrides"
            >
              <RefreshCw className="size-3.5" />
            </Button>
          </div>
        }
      />

      {banner && (
        <Alert tone="success" className="mb-4">
          {banner}
        </Alert>
      )}
      {(errMsg || rolesQuery.error) && (
        <Alert tone="danger" className="mb-4">
          {errMsg || (rolesQuery.error as Error)?.message}
        </Alert>
      )}

      {rolesQuery.isLoading ? (
        <div className="space-y-3">
          <Skeleton className="h-14 rounded-xl" />
          <Skeleton className="h-[460px] rounded-xl" />
        </div>
      ) : (
        <RbacMatrixPanel
          roles={roleRows}
          canManage={canManage}
          onSavePermissions={handleSavePermissions}
        />
      )}
    </ErpShell>
  );
}
