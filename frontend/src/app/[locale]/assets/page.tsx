'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Layers, Plus, Wrench } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, Modal, NativeSelect, PageHeader, StatusBadge } from '@/components/ui/primitives';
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
  const isKm = useLocale() === 'km';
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
  const [assetModalOpen, setAssetModalOpen] = useState(false);
  const [maintModalOpen, setMaintModalOpen] = useState(false);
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
    { accessorKey: 'asset_code', header: isKm ? 'កូដទ្រព្យសកម្ម' : 'Asset Code' },
    { accessorKey: 'name_en', header: isKm ? 'ឈ្មោះទ្រព្យសកម្ម' : 'Asset Name' },
    { accessorKey: 'category', header: isKm ? 'ប្រភេទ' : 'Category' },
    { accessorKey: 'acquisition_cost_base', header: isKm ? 'ថ្លៃដើម ($)' : 'Cost ($)' },
    { accessorKey: 'accumulated_depr_base', header: isKm ? 'រំលស់បង្គរ ($)' : 'Accum Depr ($)' },
    { accessorKey: 'net_book_value_base', header: isKm ? 'តម្លៃសៀវភៅសុទ្ធ ($)' : 'NBV ($)' },
    { accessorKey: 'status', header: isKm ? 'ស្ថានភាព' : 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'actions',
      header: isKm ? 'សកម្មភាព' : 'Actions',
      cell: ({ row }) =>
        row.original.status !== 'DISPOSED' ? (
          <Button size="sm" variant="outline" onClick={() => disposeAsset.mutate(row.original.id)}>
            {isKm ? 'លក់ចេញ ($100)' : 'Dispose ($100)'}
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
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" onClick={() => runDepr.mutate()} disabled={runDepr.isPending}>
                {isKm ? 'គណនារំលស់ប្រចាំខែ' : 'Run Monthly Depreciation'}
              </Button>
              <Button onClick={() => setAssetModalOpen(true)}>
                <Plus className="size-4" />
                {isKm ? 'ចុះបញ្ជីទ្រព្យសកម្ម' : 'Register Asset'}
              </Button>
            </div>
          }
        />

        {err && <Alert tone="danger">{err}</Alert>}
        {msg && <Alert tone="success">{msg}</Alert>}

        <Modal
          open={assetModalOpen}
          onClose={() => setAssetModalOpen(false)}
          title={isKm ? 'ចុះបញ្ជីទ្រព្យសកម្មរយៈពេលវែង' : 'Register Fixed Asset'}
          size="md"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createAsset.mutate(undefined, { onSuccess: () => setAssetModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">
                {isKm ? 'ឈ្មោះទ្រព្យសកម្ម' : 'Asset Name'} *
              </label>
              <Input
                value={nameEn}
                onChange={(e) => setNameEn(e.target.value)}
                placeholder={isKm ? 'ឧ. រថយន្តដឹកទំនិញ' : 'e.g. Delivery Van'}
                required
              />
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ថ្លៃដើម ($)' : 'Acquisition Cost ($)'}</label>
                <Input type="number" step="any" value={cost} onChange={(e) => setCost(e.target.value)} required />
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{isKm ? 'អាយុកាលប្រើប្រាស់ (ខែ)' : 'Useful Life (months)'}</label>
                <Input type="number" min="1" value={lifeMonths} onChange={(e) => setLifeMonths(e.target.value)} required />
              </div>
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setAssetModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={!nameEn || createAsset.isPending}>
                {isKm ? '+ ចុះបញ្ជីទ្រព្យសកម្ម' : '+ Register Asset'}
              </Button>
            </div>
          </form>
        </Modal>

        <Modal
          open={maintModalOpen}
          onClose={() => setMaintModalOpen(false)}
          title={isKm ? 'កត់ត្រាសេវាថែទាំទ្រព្យសកម្ម' : 'Log Asset Maintenance'}
          size="md"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              addMaint.mutate(undefined, { onSuccess: () => setMaintModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ទ្រព្យសកម្ម' : 'Asset'}</label>
              <NativeSelect value={maintAssetId || assets?.[0]?.id || ''} onChange={(e) => setMaintAssetId(e.target.value)}>
                {(assets || []).map((a) => <option key={a.id} value={a.id}>{a.asset_code} — {a.name_en}</option>)}
              </NativeSelect>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'សេវាថែទាំ / ជួសជុល' : 'Service / Repair'} *</label>
              <Input value={maintDesc} onChange={(e) => setMaintDesc(e.target.value)} placeholder={isKm ? 'សេវាថែទាំ / ជួសជុល' : 'Service / Repair'} required />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ចំណាយ ($)' : 'Cost ($)'}</label>
              <Input type="number" step="any" value={maintCost} onChange={(e) => setMaintCost(e.target.value)} required />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setMaintModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={!assets?.length || addMaint.isPending}>
                {isKm ? '+ កត់ត្រាថែទាំ' : '+ Log Service'}
              </Button>
            </div>
          </form>
        </Modal>

        <Card>
          <CardHeader><CardTitle className="khmer-safe">{isKm ? 'បញ្ជីទ្រព្យសកម្មរយៈពេលវែង' : 'Fixed Asset Register'}</CardTitle></CardHeader>
          <CardContent><DataTable data={assets || []} columns={cols} searchPlaceholder={isKm ? 'ស្វែងរកទ្រព្យសកម្ម...' : 'Search assets...'} /></CardContent>
        </Card>

        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <CardTitle className="khmer-safe">{isKm ? `កំណត់ត្រាថែទាំទ្រព្យសកម្ម (${maintenance?.length || 0})` : `Asset Maintenance Log (${maintenance?.length || 0})`}</CardTitle>
              <Button size="sm" variant="outline" disabled={!assets?.length} onClick={() => setMaintModalOpen(true)}>
                <Wrench className="size-3.5" /> {isKm ? '+ កត់ត្រាថែទាំ' : '+ Log Service'}
              </Button>
            </CardHeader>
            <CardContent className="text-xs">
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
            <CardHeader><CardTitle className="khmer-safe">{isKm ? `ប្រវត្តិតារាងរំលស់ (${schedules?.length || 0})` : `Depreciation Schedule History (${schedules?.length || 0})`}</CardTitle></CardHeader>
            <CardContent className="space-y-1.5 text-xs">
              {(!schedules || schedules.length === 0) ? (
                <p className="text-muted-foreground">{isKm ? 'មិនទាន់មានកំណត់ត្រារំលស់នៅឡើយទេ។' : 'No depreciation periods posted yet.'}</p>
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
