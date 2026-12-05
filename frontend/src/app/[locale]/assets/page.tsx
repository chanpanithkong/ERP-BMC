'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Layers } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, NativeSelect, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface AssetRow {
  id: string;
  asset_code: string;
  name_en: string;
  category: string;
  acquisition_cost_base: string;
  accumulated_depr_base: string;
  net_book_value_base: string;
  status: string;
}

export default function AssetsPage() {
  const t = useTranslations('pages.assets');
  const qc = useQueryClient();
  const { data: assets } = useQuery({ queryKey: ['fam-assets'], queryFn: () => apiFetch<AssetRow[]>('/assets') });
  const { data: maintenance } = useQuery({
    queryKey: ['fam-maint'],
    queryFn: () => apiFetch<Array<{ id: string; asset_id: string; maintenance_date: string; description: string; cost_base: string }>>('/assets/maintenance'),
  });
  const { data: schedules } = useQuery({
    queryKey: ['fam-sched'],
    queryFn: () => apiFetch<Array<{ id: string; period_date: string; depreciation_base: string; net_book_value_base: string; is_posted: boolean }>>('/assets/depreciation-schedules'),
  });

  const [nameEn, setNameEn] = useState('');
  const [cost, setCost] = useState('1200.0000');
  const [lifeMonths, setLifeMonths] = useState('36');
  const [maintAssetId, setMaintAssetId] = useState('');
  const [maintDesc, setMaintDesc] = useState('');
  const [maintCost, setMaintCost] = useState('75.0000');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const addMaint = useMutation({
    mutationFn: () =>
      apiFetch(`/assets/${maintAssetId || assets?.[0]?.id}/maintenance`, {
        method: 'POST',
        body: JSON.stringify({
          maintenance_date: new Date().toISOString().slice(0, 10),
          description: maintDesc,
          cost_base: maintCost,
        }),
      }),
    onSuccess: () => {
      setErr('');
      setMaintDesc('');
      setMsg('Maintenance record logged.');
      qc.invalidateQueries({ queryKey: ['fam-maint'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const createAsset = useMutation({
    mutationFn: () =>
      apiFetch('/fixed-assets', {
        method: 'POST',
        body: JSON.stringify({
          name_en: nameEn,
          acquisition_date: new Date().toISOString().slice(0, 10),
          acquisition_cost_base: cost,
          useful_life_months: Number(lifeMonths) || 60,
        }),
      }),
    onSuccess: () => {
      setErr('');
      setNameEn('');
      setMsg('Fixed asset registered.');
      qc.invalidateQueries({ queryKey: ['fam-assets'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const runDepr = useMutation({
    mutationFn: () =>
      apiFetch<{ total_depreciation_base: string }>(`/fixed-assets/depreciation/run?posting_date=${new Date().toISOString().slice(0, 10)}`, {
        method: 'POST',
      }),
    onSuccess: (d) => {
      setErr('');
      setMsg(`Depreciation run posted ($${d.total_depreciation_base}).`);
      qc.invalidateQueries({ queryKey: ['fam-assets'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const disposeAsset = useMutation({
    mutationFn: (assetId: string) =>
      apiFetch(`/assets/${assetId}/dispose`, {
        method: 'POST',
        body: JSON.stringify({ disposal_date: new Date().toISOString().slice(0, 10), proceeds_base: '100.0000' }),
      }),
    onSuccess: () => {
      setErr('');
      setMsg('Asset disposed and GL gain/loss posted.');
      qc.invalidateQueries({ queryKey: ['fam-assets'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const cols: ColumnDef<AssetRow>[] = [
    { accessorKey: 'asset_code', header: 'Asset Code' },
    { accessorKey: 'name_en', header: 'Asset Name' },
    { accessorKey: 'category', header: 'Category' },
    { accessorKey: 'acquisition_cost_base', header: 'Cost ($)' },
    { accessorKey: 'accumulated_depr_base', header: 'Accum Depr ($)' },
    { accessorKey: 'net_book_value_base', header: 'NBV ($)' },
    { accessorKey: 'status', header: 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'actions',
      header: 'Actions',
      cell: ({ row }) =>
        row.original.status !== 'DISPOSED' ? (
          <Button size="sm" variant="outline" onClick={() => disposeAsset.mutate(row.original.id)}>
            Dispose ($100)
          </Button>
        ) : null,
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={Layers}
          title={t('title')}
          description={t('desc')}
          actions={
            <Button onClick={() => runDepr.mutate()} disabled={runDepr.isPending}>
              Run Monthly Depreciation
            </Button>
          }
        />

        {err && <Alert tone="danger">{err}</Alert>}
        {msg && <Alert tone="success">{msg}</Alert>}

        <Card className="p-4">
          <div className="grid gap-2 sm:grid-cols-4">
            <Input value={nameEn} onChange={(e) => setNameEn(e.target.value)} placeholder="Asset Name (e.g. Delivery Van)" />
            <Input value={cost} onChange={(e) => setCost(e.target.value)} placeholder="Cost ($)" />
            <Input value={lifeMonths} onChange={(e) => setLifeMonths(e.target.value)} placeholder="Useful Life (months)" />
            <Button onClick={() => createAsset.mutate()} disabled={!nameEn || createAsset.isPending}>+ Register Asset</Button>
          </div>
        </Card>

        <Card>
          <CardHeader><CardTitle>Fixed Asset Register</CardTitle></CardHeader>
          <CardContent><DataTable data={assets || []} columns={cols} searchPlaceholder="Search assets..." /></CardContent>
        </Card>

        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader><CardTitle>Asset Maintenance Log ({maintenance?.length || 0})</CardTitle></CardHeader>
            <CardContent className="space-y-3 text-xs">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  addMaint.mutate();
                }}
                className="grid gap-2 sm:grid-cols-4"
              >
                <NativeSelect value={maintAssetId || assets?.[0]?.id || ''} onChange={(e) => setMaintAssetId(e.target.value)}>
                  {(assets || []).map((a) => <option key={a.id} value={a.id}>{a.asset_code}</option>)}
                </NativeSelect>
                <Input value={maintDesc} onChange={(e) => setMaintDesc(e.target.value)} placeholder="Service / Repair" required />
                <Input value={maintCost} onChange={(e) => setMaintCost(e.target.value)} placeholder="Cost ($)" />
                <Button type="submit" size="sm" disabled={!assets?.length || addMaint.isPending}>+ Log Service</Button>
              </form>
              <div className="space-y-1.5">
                {(maintenance || []).slice(0, 8).map((m) => (
                  <div key={m.id} className="flex justify-between rounded border px-2.5 py-1.5">
                    <span>{m.maintenance_date} — {m.description}</span>
                    <span className="font-mono font-semibold">${m.cost_base}</span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle>Depreciation Schedule History ({schedules?.length || 0})</CardTitle></CardHeader>
            <CardContent className="space-y-1.5 text-xs">
              {(!schedules || schedules.length === 0) ? (
                <p className="text-muted-foreground">No depreciation periods posted yet.</p>
              ) : (
                schedules.slice(0, 8).map((s) => (
                  <div key={s.id} className="flex items-center justify-between rounded border px-2.5 py-1.5 font-mono">
                    <span>{s.period_date} · Depr ${s.depreciation_base} · NBV ${s.net_book_value_base}</span>
                    <Badge tone={s.is_posted ? 'success' : 'default'}>{s.is_posted ? 'POSTED' : 'SCHEDULED'}</Badge>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </ErpShell>
  );
}
