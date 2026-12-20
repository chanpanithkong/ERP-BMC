'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Plus, Warehouse } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, CardContent, CardHeader, CardTitle, Input, Modal, NativeSelect, PageHeader, StatCard, StatusBadge } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';
import { useBarcodeScanner } from '@/lib/use-barcode-scanner';

interface WarehouseItem { id: string; code: string; name_en: string; name_km: string; }
interface TransferItem { id: string; doc_no: string; qty: string; status: string; }
interface CountItem { id: string; doc_no: string; count_date: string; status: string; }

export default function WarehousePage() {
  const isKm = useLocale() === 'km';
  const t = useTranslations('pages.warehouse');
  const qc = useQueryClient();
  const { data: warehouses } = useQuery({ queryKey: ['wh-list'], queryFn: () => apiFetch<WarehouseItem[]>('/warehouse/warehouses') });
  const { data: bins } = useQuery({ queryKey: ['wh-bins'], queryFn: () => apiFetch<Array<{ id: string }>>('/warehouse/bins') });
  const { data: transfers } = useQuery({ queryKey: ['wh-trf'], queryFn: () => apiFetch<TransferItem[]>('/warehouse/transfers') });
  const { data: counts } = useQuery({ queryKey: ['wh-cnt'], queryFn: () => apiFetch<CountItem[]>('/warehouse/counts') });
  const { data: inspections } = useQuery({ queryKey: ['wh-qc'], queryFn: () => apiFetch<Array<{ id: string; source_type: string; qty_inspected: string; qty_passed: string; qty_failed: string; status: string }>>('/warehouse/inspections') });
  const { data: putaways } = useQuery({ queryKey: ['wh-putaway'], queryFn: () => apiFetch<Array<{ id: string; qty: string; status: string }>>('/warehouse/putaway') });
  const { data: packages } = useQuery({ queryKey: ['wh-pkgs'], queryFn: () => apiFetch<Array<{ id: string; package_no: string; weight_kg: string; status: string }>>('/warehouse/packages') });
  const { data: products } = useQuery({ queryKey: ['mdm-prods-wh'], queryFn: () => apiFetch<{ items: Array<{ id: string; sku: string; barcode?: string; name_en: string; name_km?: string }> }>('/mdm/products?limit=100') });

  useBarcodeScanner({
    onScan: (code) => {
      const hit = products?.items.find((p) => p.barcode === code || p.sku.toLowerCase() === code.toLowerCase());
      if (hit) {
        setProdId(hit.id);
        setMsg(`Scanned SKU/Barcode: ${hit.sku} — ${hit.name_en}`);
      } else {
        setMsg(`Scanned barcode: ${code}`);
      }
    },
  });

  const [whId, setWhId] = useState('');
  const [prodId, setProdId] = useState('');
  const [countedQty, setCountedQty] = useState('10');
  const [pkgNo, setPkgNo] = useState('');
  const [pkgWeight, setPkgWeight] = useState('2.5000');
  const [putQty, setPutQty] = useState('10');
  const [countModalOpen, setCountModalOpen] = useState(false);
  const [pkgModalOpen, setPkgModalOpen] = useState(false);
  const [putawayModalOpen, setPutawayModalOpen] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const createPutaway = useMutation({
    mutationFn: () =>
      apiFetch('/warehouse/putaway', {
        method: 'POST',
        body: JSON.stringify({
          warehouse_id: whId || warehouses?.[0]?.id,
          product_id: prodId || products?.items?.[0]?.id,
          qty: putQty,
        }),
      }),
    onSuccess: () => {
      setErr('');
      setMsg('Putaway task created (PENDING).');
      qc.invalidateQueries({ queryKey: ['wh-putaway'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const completePutaway = useMutation({
    mutationFn: (id: string) => apiFetch(`/warehouse/putaway/${id}/complete`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      setMsg('Putaway task completed.');
      qc.invalidateQueries({ queryKey: ['wh-putaway'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const createPackage = useMutation({
    mutationFn: () =>
      apiFetch('/warehouse/packages', {
        method: 'POST',
        body: JSON.stringify({ package_no: pkgNo, weight_kg: pkgWeight }),
      }),
    onSuccess: () => {
      setErr('');
      setPkgNo('');
      setMsg('WMS Package packed.');
      qc.invalidateQueries({ queryKey: ['wh-pkgs'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const createCount = useMutation({
    mutationFn: () =>
      apiFetch('/warehouse/counts', {
        method: 'POST',
        body: JSON.stringify({
          warehouse_id: whId || warehouses?.[0]?.id,
          count_date: new Date().toISOString().slice(0, 10),
          lines: [{ product_id: prodId || products?.items?.[0]?.id, counted_qty: countedQty }],
        }),
      }),
    onSuccess: () => {
      setErr('');
      setMsg('Cycle count created (DRAFT).');
      qc.invalidateQueries({ queryKey: ['wh-cnt'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const postCount = useMutation({
    mutationFn: (id: string) => apiFetch(`/warehouse/counts/${id}/post`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      setMsg('Cycle count variance posted to Inventory & GL (PR-14).');
      qc.invalidateQueries({ queryKey: ['wh-cnt'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const whCols: ColumnDef<WarehouseItem>[] = [
    { accessorKey: 'code', header: isKm ? 'កូដ' : 'Code' },
    { accessorKey: 'name_en', header: isKm ? 'ឈ្មោះ (អង់គ្លេស)' : 'Name (EN)' },
    { accessorKey: 'name_km', header: isKm ? 'ឈ្មោះ (ខ្មែរ)' : 'Name (KM)' },
  ];

  const trfCols: ColumnDef<TransferItem>[] = [
    { accessorKey: 'doc_no', header: isKm ? 'លេខផ្ទេរ' : 'Transfer No' },
    { accessorKey: 'qty', header: isKm ? 'បរិមាណ' : 'Qty' },
    { accessorKey: 'status', header: isKm ? 'ស្ថានភាព' : 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
  ];

  const cntCols: ColumnDef<CountItem>[] = [
    { accessorKey: 'doc_no', header: isKm ? 'លេខរាប់' : 'Count No' },
    { accessorKey: 'count_date', header: isKm ? 'កាលបរិច្ឆេទ' : 'Date' },
    { accessorKey: 'status', header: isKm ? 'ស្ថានភាព' : 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'actions',
      header: isKm ? 'សកម្មភាព' : 'Actions',
      cell: ({ row }) =>
        row.original.status === 'DRAFT' ? (
          <Button size="sm" variant="outline" onClick={() => postCount.mutate(row.original.id)}>{isKm ? 'បញ្ចូលគម្លាត' : 'Post Variance'}</Button>
        ) : null,
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={Warehouse}
          title={t('title')}
          description={t('desc')}
          actions={
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" onClick={() => setPutawayModalOpen(true)} disabled={!warehouses?.length || !products?.items?.length}>
                <Plus className="size-4" /> {isKm ? '+ បន្ថែមដាក់ចូលធ្នើរ' : 'New Putaway'}
              </Button>
              <Button variant="outline" onClick={() => setPkgModalOpen(true)}>
                <Plus className="size-4" /> {isKm ? '+ វេចខ្ចប់ទំនិញ' : 'Pack Parcel'}
              </Button>
              <Button onClick={() => setCountModalOpen(true)} disabled={!warehouses?.length || !products?.items?.length}>
                <Plus className="size-4" /> {isKm ? 'បង្កើតការរាប់ស្តុកថ្មី (PR-14)' : 'New Cycle Count (PR-14)'}
              </Button>
            </div>
          }
        />
        {err && <Alert tone="danger">{err}</Alert>}
        {msg && <Alert tone="success">{msg}</Alert>}

        <Modal
          open={countModalOpen}
          onClose={() => setCountModalOpen(false)}
          title={isKm ? 'បង្កើតការរាប់ស្តុកថ្មី (PR-14)' : 'New Cycle Count (PR-14)'}
          size="md"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createCount.mutate(undefined, { onSuccess: () => setCountModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ឃ្លាំង' : 'Warehouse'}</label>
              <NativeSelect value={whId || warehouses?.[0]?.id || ''} onChange={(e) => setWhId(e.target.value)}>
                {warehouses?.map((w) => <option key={w.id} value={w.id}>{w.code} — {w.name_en}</option>)}
              </NativeSelect>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ផលិតផល' : 'Product / SKU'}</label>
              <NativeSelect value={prodId || products?.items?.[0]?.id || ''} onChange={(e) => setProdId(e.target.value)}>
                {products?.items?.map((p) => <option key={p.id} value={p.id}>{p.sku} — {isKm ? (p.name_km || p.name_en) : p.name_en}</option>)}
              </NativeSelect>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'បរិមាណដែលបានរាប់' : 'Counted Qty'}</label>
              <Input type="number" step="any" value={countedQty} onChange={(e) => setCountedQty(e.target.value)} required />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setCountModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={!warehouses?.length || !products?.items?.length || createCount.isPending}>
                {isKm ? '+ បង្កើតការរាប់' : '+ Create Count'}
              </Button>
            </div>
          </form>
        </Modal>

        <Modal
          open={pkgModalOpen}
          onClose={() => setPkgModalOpen(false)}
          title={isKm ? 'វេចខ្ចប់ទំនិញដឹកជញ្ជូន WMS' : 'Pack WMS Dispatch Parcel'}
          size="md"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createPackage.mutate(undefined, { onSuccess: () => setPkgModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'លេខកញ្ចប់' : 'Package No'} *</label>
              <Input value={pkgNo} onChange={(e) => setPkgNo(e.target.value)} placeholder="PKG-001" required />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ទម្ងន់ (គីឡូក្រាម)' : 'Weight (kg)'}</label>
              <Input type="number" step="any" value={pkgWeight} onChange={(e) => setPkgWeight(e.target.value)} required />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setPkgModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={!pkgNo || createPackage.isPending}>
                {isKm ? '+ វេចខ្ចប់ទំនិញ' : '+ Pack Parcel'}
              </Button>
            </div>
          </form>
        </Modal>

        <Modal
          open={putawayModalOpen}
          onClose={() => setPutawayModalOpen(false)}
          title={isKm ? 'បង្កើតភារកិច្ចដាក់ចូលធ្នើរ' : 'Create Putaway Task'}
          size="md"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createPutaway.mutate(undefined, { onSuccess: () => setPutawayModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ឃ្លាំង' : 'Warehouse'}</label>
              <NativeSelect value={whId || warehouses?.[0]?.id || ''} onChange={(e) => setWhId(e.target.value)}>
                {warehouses?.map((w) => <option key={w.id} value={w.id}>{w.code} — {w.name_en}</option>)}
              </NativeSelect>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ផលិតផល' : 'Product / SKU'}</label>
              <NativeSelect value={prodId || products?.items?.[0]?.id || ''} onChange={(e) => setProdId(e.target.value)}>
                {products?.items?.map((p) => <option key={p.id} value={p.id}>{p.sku} — {isKm ? (p.name_km || p.name_en) : p.name_en}</option>)}
              </NativeSelect>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'បរិមាណដាក់ចូលធ្នើរ' : 'Putaway Qty'}</label>
              <Input type="number" step="any" value={putQty} onChange={(e) => setPutQty(e.target.value)} required />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setPutawayModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={!warehouses?.length || !products?.items?.length || createPutaway.isPending}>
                {isKm ? '+ បន្ថែមដាក់ចូលធ្នើរ' : '+ New Putaway'}
              </Button>
            </div>
          </form>
        </Modal>

        <div className="grid gap-4 md:grid-cols-4">
          <StatCard label={isKm ? 'ឃ្លាំងស្តុក' : 'Warehouses'} value={warehouses?.length || 0} />
          <StatCard label={isKm ? 'ធ្នើរផ្ទុកទំនិញ' : 'Storage Bins'} value={bins?.length || 0} tone="info" />
          <StatCard label={isKm ? 'ការផ្ទេរស្តុក' : 'Stock Transfers'} value={transfers?.length || 0} tone="gold" />
          <StatCard label={isKm ? 'ការត្រួតពិនិត្យ QC' : 'QC Inspections'} value={inspections?.length || 0} />
        </div>

        <div className="grid gap-6 lg:grid-cols-3">
          <Card>
            <CardHeader><CardTitle className="khmer-safe">{isKm ? 'ឃ្លាំងស្តុក' : 'Warehouses'}</CardTitle></CardHeader>
            <CardContent><DataTable data={warehouses || []} columns={whCols} searchPlaceholder={isKm ? 'ស្វែងរកឃ្លាំង...' : 'Search warehouses...'} /></CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="khmer-safe">{isKm ? 'ការផ្ទេរស្តុក ២ ជំហាន' : '2-Step Transfers'}</CardTitle></CardHeader>
            <CardContent><DataTable data={transfers || []} columns={trfCols} searchPlaceholder={isKm ? 'ស្វែងរកការផ្ទេរ...' : 'Search transfers...'} /></CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="khmer-safe">{isKm ? 'ការរាប់ស្តុកតាមវដ្ត' : 'Cycle Counts'}</CardTitle></CardHeader>
            <CardContent><DataTable data={counts || []} columns={cntCols} searchPlaceholder={isKm ? 'ស្វែងរកការរាប់...' : 'Search counts...'} /></CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader className="flex-row items-center justify-between space-y-0">
            <CardTitle className="khmer-safe">{isKm ? 'កញ្ចប់ដឹកជញ្ជូន WMS' : 'WMS Dispatch Packages'} ({packages?.length || 0})</CardTitle>
            <Button size="sm" variant="outline" onClick={() => setPkgModalOpen(true)}>
              <Plus className="size-3.5" /> {isKm ? '+ វេចខ្ចប់ទំនិញ' : '+ Pack Parcel'}
            </Button>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="grid gap-2 sm:grid-cols-3 text-xs">
              {(packages || []).slice(0, 9).map((p) => (
                <div key={p.id} className="flex items-center justify-between rounded border px-2.5 py-1.5">
                  <span className="font-mono font-semibold">{p.package_no}</span>
                  <span>{p.weight_kg} kg · {p.status}</span>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <CardTitle className="khmer-safe">{isKm ? 'ភារកិច្ចដាក់ចូលធ្នើរ' : 'Putaway Tasks'} ({putaways?.length || 0})</CardTitle>
              <Button size="sm" variant="outline" onClick={() => setPutawayModalOpen(true)} disabled={!warehouses?.length || !products?.items?.length}>
                <Plus className="size-3.5" /> {isKm ? '+ បន្ថែមដាក់ចូលធ្នើរ' : '+ New Putaway'}
              </Button>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div className="space-y-1.5">
                {(putaways || []).slice(0, 8).map((pt) => (
                  <div key={pt.id} className="flex items-center justify-between rounded border px-2.5 py-1.5">
                    <span>{isKm ? 'បរិមាណ៖' : 'Qty:'} <strong className="font-mono">{pt.qty}</strong> · {pt.status}</span>
                    {pt.status !== 'COMPLETED' && (
                      <Button size="sm" variant="outline" onClick={() => completePutaway.mutate(pt.id)}>{isKm ? 'បញ្ចប់' : 'Complete'}</Button>
                    )}
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="khmer-safe">{isKm ? 'ការត្រួតពិនិត្យគុណភាព QC' : 'QC Inspections'} ({inspections?.length || 0})</CardTitle></CardHeader>
            <CardContent className="space-y-1.5 text-xs">
              {(!inspections || inspections.length === 0) ? (
                <p className="text-muted-foreground">{isKm ? 'មិនទាន់មានកំណត់ត្រាត្រួតពិនិត្យគុណភាពនៅឡើយទេ។' : 'No quality inspections logged yet.'}</p>
              ) : (
                inspections.slice(0, 8).map((qcRow) => (
                  <div key={qcRow.id} className="flex items-center justify-between rounded border px-2.5 py-1.5">
                    <span>{qcRow.source_type} · Inspected {qcRow.qty_inspected} (Pass {qcRow.qty_passed} / Fail {qcRow.qty_failed})</span>
                    <StatusBadge status={qcRow.status} />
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
