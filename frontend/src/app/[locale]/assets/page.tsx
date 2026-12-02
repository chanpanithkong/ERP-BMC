'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Layers } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, CardContent, CardHeader, CardTitle, Input, PageHeader, StatusBadge } from '@/components/ui/primitives';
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

  const [nameEn, setNameEn] = useState('');
  const [cost, setCost] = useState('1200.0000');
  const [lifeMonths, setLifeMonths] = useState('36');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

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
      </div>
    </ErpShell>
  );
}
