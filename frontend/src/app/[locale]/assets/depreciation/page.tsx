'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Layers, Play, RefreshCw } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, PageHeader } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface DeprRow {
  id: string;
  asset_id: string;
  period_date: string;
  depreciation_base: string;
  accumulated_base?: string;
  net_book_value_base: string;
  is_posted: boolean;
}

export default function AssetDepreciationPage() {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [postingDate, setPostingDate] = useState(new Date().toISOString().slice(0, 10));
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: rawRows, isLoading, refetch } = useQuery({
    queryKey: ['fa-depr-schedules'],
    queryFn: () => apiFetch<DeprRow[] | { items: DeprRow[] }>('/assets/depreciation-schedules'),
  });
  const rows: DeprRow[] = Array.isArray(rawRows) ? rawRows : rawRows?.items || [];

  const runDepr = useMutation({
    mutationFn: () => apiFetch<{ total_depreciation_base?: string; assets_depreciated?: number }>(`/fixed-assets/depreciation/run?posting_date=${postingDate}`, { method: 'POST' }),
    onSuccess: (res) => {
      setErr('');
      setMsg(`Monthly depreciation run posted ($${Number(res.total_depreciation_base || 0).toFixed(2)} across ${res.assets_depreciated ?? 0} assets).`);
      qc.invalidateQueries({ queryKey: ['fa-depr-schedules'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const columns: ColumnDef<DeprRow>[] = [
    { accessorKey: 'period_date', header: 'Period Date' },
    { accessorKey: 'asset_id', header: 'Asset ID', cell: ({ row }) => <span className="font-mono text-xs">{row.original.asset_id}</span> },
    { accessorKey: 'depreciation_base', header: 'Depreciation ($)', cell: ({ row }) => <span className="tabular">${Number(row.original.depreciation_base || 0).toFixed(2)}</span> },
    { accessorKey: 'net_book_value_base', header: 'NBV ($)', cell: ({ row }) => <span className="tabular font-medium">${Number(row.original.net_book_value_base || 0).toFixed(2)}</span> },
    { accessorKey: 'is_posted', header: 'Posted', cell: ({ row }) => <Badge tone={row.original.is_posted ? 'success' : 'neutral'}>{row.original.is_posted ? 'POSTED' : 'PLANNED'}</Badge> },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={Layers}
          title={isKm ? 'កាលវិភាគរំលស់ទ្រព្យសកម្ម (UI-FA-02)' : 'Fixed Asset Depreciation (UI-FA-02)'}
          description="Compute monthly straight-line depreciation across active fixed assets and post GL PR-25 (Dr 6410 / Cr 1590)"
          actions={
            <Button variant="outline" size="sm" onClick={() => refetch()}>
              <RefreshCw className="size-3.5" />
              Refresh
            </Button>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Card className="p-5">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              runDepr.mutate();
            }}
            className="flex flex-wrap items-end gap-3"
          >
            <div className="space-y-1">
              <label className="text-xs text-muted-foreground">Depreciation Posting Date</label>
              <Input type="date" required value={postingDate} onChange={(e) => setPostingDate(e.target.value)} className="w-44" />
            </div>
            <Button type="submit" disabled={runDepr.isPending}>
              <Play className="size-3.5" />
              {runDepr.isPending ? 'Posting...' : 'Run Monthly Depreciation & Post GL'}
            </Button>
          </form>
        </Card>

        {isLoading ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">Loading schedules...</Card>
        ) : (
          <DataTable columns={columns} data={rows} />
        )}
      </div>
    </ErpShell>
  );
}
