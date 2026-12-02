'use client';

import { useQuery } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { ShieldCheck } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Card, CardContent, CardHeader, CardTitle, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface TenantRow {
  id: string;
  code: string;
  name: string;
  plan_code: string;
  status: string;
  max_companies: number;
  max_users: number;
}

export default function PlatformTenantsPage() {
  const t = useTranslations('pages.platform');
  const { data: tenants } = useQuery({ queryKey: ['platform-tenants'], queryFn: () => apiFetch<TenantRow[]>('/platform/tenants') });

  const cols: ColumnDef<TenantRow>[] = [
    { accessorKey: 'code', header: 'Code' },
    { accessorKey: 'name', header: 'Tenant Name' },
    { accessorKey: 'plan_code', header: 'Plan' },
    { accessorKey: 'max_companies', header: 'Max Companies' },
    { accessorKey: 'max_users', header: 'Max Users' },
    { accessorKey: 'status', header: 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader icon={ShieldCheck} title={t('title')} description={t('desc')} />
        <Card>
          <CardHeader><CardTitle>Tenant Isolation Registry</CardTitle></CardHeader>
          <CardContent><DataTable data={tenants || []} columns={cols} searchPlaceholder="Search tenants..." /></CardContent>
        </Card>
      </div>
    </ErpShell>
  );
}
