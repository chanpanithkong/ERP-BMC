'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { ShieldCheck } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, CardContent, CardHeader, CardTitle, Input, NativeSelect, PageHeader, StatusBadge } from '@/components/ui/primitives';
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
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [code, setCode] = useState('');
  const [name, setName] = useState('');
  const [planCode, setPlanCode] = useState('ENTERPRISE');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const { data: tenants } = useQuery({ queryKey: ['platform-tenants'], queryFn: () => apiFetch<TenantRow[]>('/platform/tenants') });

  const createTenant = useMutation({
    mutationFn: () =>
      apiFetch<{ code: string }>('/platform/tenants', {
        method: 'POST',
        body: JSON.stringify({ code, name, plan_code: planCode, max_companies: 10, max_users: 250 }),
      }),
    onSuccess: (d) => {
      setErr('');
      setCode('');
      setName('');
      setMsg(`Tenant ${d.code} provisioned.`);
      qc.invalidateQueries({ queryKey: ['platform-tenants'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const cols: ColumnDef<TenantRow>[] = [
    { accessorKey: 'code', header: isKm ? 'កូដ' : 'Code' },
    { accessorKey: 'name', header: isKm ? 'ឈ្មោះអង្គភាព Tenant' : 'Tenant Name' },
    { accessorKey: 'plan_code', header: isKm ? 'គម្រោង' : 'Plan' },
    { accessorKey: 'max_companies', header: isKm ? 'ក្រុមហ៊ុនអតិបរមា' : 'Max Companies' },
    { accessorKey: 'max_users', header: isKm ? 'អ្នកប្រើអតិបរមា' : 'Max Users' },
    { accessorKey: 'status', header: isKm ? 'ស្ថានភាព' : 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader icon={ShieldCheck} title={t('title')} description={t('desc')} />
        {err && <Alert tone="danger">{err}</Alert>}
        {msg && <Alert tone="success">{msg}</Alert>}
        <Card className="p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createTenant.mutate();
            }}
            className="grid gap-2 sm:grid-cols-4"
          >
            <Input value={code} onChange={(e) => setCode(e.target.value)} placeholder={isKm ? 'កូដ Tenant (ឧ. ACME-KH)' : 'Tenant Code (e.g. ACME-KH)'} required />
            <Input value={name} onChange={(e) => setName(e.target.value)} placeholder={isKm ? 'ឈ្មោះអង្គភាព Tenant' : 'Tenant Organization Name'} required />
            <NativeSelect value={planCode} onChange={(e) => setPlanCode(e.target.value)}>
              <option value="STARTER">STARTER</option>
              <option value="GROWTH">GROWTH</option>
              <option value="ENTERPRISE">ENTERPRISE</option>
            </NativeSelect>
            <Button type="submit" disabled={!code || !name || createTenant.isPending}>{isKm ? '+ បង្កើត Tenant' : '+ Provision Tenant'}</Button>
          </form>
        </Card>
        <Card>
          <CardHeader><CardTitle className="khmer-safe">{isKm ? 'បញ្ជី Tenant ឯករាជ្យតាមអង្គភាព' : 'Tenant Isolation Registry'}</CardTitle></CardHeader>
          <CardContent><DataTable data={tenants || []} columns={cols} searchPlaceholder={isKm ? 'ស្វែងរក Tenant...' : 'Search tenants...'} /></CardContent>
        </Card>
      </div>
    </ErpShell>
  );
}
