'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Warehouse } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, CardContent, CardHeader, CardTitle, Input, NativeSelect, PageHeader, StatCard, StatusBadge } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface WarehouseItem { id: string; code: string; name_en: string; name_km: string; }
interface TransferItem { id: string; doc_no: string; qty: string; status: string; }
interface CountItem { id: string; doc_no: string; count_date: string; status: string; }

export default function WarehousePage() {
  const t = useTranslations('pages.warehouse');
  const qc = useQueryClient();
  const { data: warehouses } = useQuery({ queryKey: ['wh-list'], queryFn: () => apiFetch<WarehouseItem[]>('/warehouse/warehouses') });
  const { data: bins } = useQuery({ queryKey: ['wh-bins'], queryFn: () => apiFetch<Array<{ id: string }>>('/warehouse/bins') });
  const { data: transfers } = useQuery({ queryKey: ['wh-trf'], queryFn: () => apiFetch<TransferItem[]>('/warehouse/transfers') });
  const { data: counts } = useQuery({ queryKey: ['wh-cnt'], queryFn: () => apiFetch<CountItem[]>('/warehouse/counts') });
  const { data: inspections } = useQuery({ queryKey: ['wh-qc'], queryFn: () => apiFetch<Array<{ id: string; source_type: string; qty_inspected: string; qty_passed: string; qty_failed: string; status: string }>>('/warehouse/inspections') });
  const { data: putaways } = useQuery({ queryKey: ['wh-putaway'], queryFn: () => apiFetch<Array<{ id: string; qty: string; status: string }>>('/warehouse/putaway') });
  const { data: packages } = useQuery({ queryKey: ['wh-pkgs'], queryFn: () => apiFetch<Array<{ id: string; package_no: string; weight_kg: string; status: string }>>('/warehouse/packages') });
  const { data: products } = useQuery({ queryKey: ['mdm-prods-wh'], queryFn: () => apiFetch<{ items: Array<{ id: string; sku: string; name_en: string }> }>('/mdm/products') });

  const [whId, setWhId] = useState('');
  const [prodId, setProdId] = useState('');
  const [countedQty, setCountedQty] = useState('10');
  const [pkgNo, setPkgNo] = useState('');
  const [pkgWeight, setPkgWeight] = useState('2.5000');
  const [putQty, setPutQty] = useState('10');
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
    { accessorKey: 'code', header: 'Code' },
    { accessorKey: 'name_en', header: 'Name (EN)' },
    { accessorKey: 'name_km', header: 'Name (KM)' },
  ];

  const trfCols: ColumnDef<TransferItem>[] = [
    { accessorKey: 'doc_no', header: 'Transfer No' },
    { accessorKey: 'qty', header: 'Qty' },
    { accessorKey: 'status', header: 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
  ];

  const cntCols: ColumnDef<CountItem>[] = [
    { accessorKey: 'doc_no', header: 'Count No' },
    { accessorKey: 'count_date', header: 'Date' },
    { accessorKey: 'status', header: 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'actions',
      header: 'Actions',
      cell: ({ row }) =>
        row.original.status === 'DRAFT' ? (
          <Button size="sm" variant="outline" onClick={() => postCount.mutate(row.original.id)}>Post Variance</Button>
        ) : null,
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader icon={Warehouse} title={t('title')} description={t('desc')} />
        {err && <Alert tone="danger">{err}</Alert>}
        {msg && <Alert tone="success">{msg}</Alert>}

        <div className="grid gap-4 md:grid-cols-4">
          <StatCard label="Warehouses" value={warehouses?.length || 0} />
          <StatCard label="Storage Bins" value={bins?.length || 0} tone="info" />
          <StatCard label="Stock Transfers" value={transfers?.length || 0} tone="gold" />
          <StatCard label="QC Inspections" value={inspections?.length || 0} />
        </div>

        <Card className="p-4 space-y-2">
          <h3 className="text-sm font-semibold">New Cycle Count (PR-14)</h3>
          <div className="grid gap-2 sm:grid-cols-4">
            <NativeSelect value={whId || warehouses?.[0]?.id || ''} onChange={(e) => setWhId(e.target.value)}>
              {warehouses?.map((w) => <option key={w.id} value={w.id}>{w.code}</option>)}
            </NativeSelect>
            <NativeSelect value={prodId || products?.items?.[0]?.id || ''} onChange={(e) => setProdId(e.target.value)}>
              {products?.items?.map((p) => <option key={p.id} value={p.id}>{p.sku} — {p.name_en}</option>)}
            </NativeSelect>
            <Input value={countedQty} onChange={(e) => setCountedQty(e.target.value)} placeholder="Counted Qty" />
            <Button onClick={() => createCount.mutate()} disabled={!warehouses?.length || !products?.items?.length || createCount.isPending}>+ Create Count</Button>
          </div>
        </Card>

        <div className="grid gap-6 lg:grid-cols-3">
          <Card>
            <CardHeader><CardTitle>Warehouses</CardTitle></CardHeader>
            <CardContent><DataTable data={warehouses || []} columns={whCols} searchPlaceholder="Search warehouses..." /></CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>2-Step Transfers</CardTitle></CardHeader>
            <CardContent><DataTable data={transfers || []} columns={trfCols} searchPlaceholder="Search transfers..." /></CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Cycle Counts</CardTitle></CardHeader>
            <CardContent><DataTable data={counts || []} columns={cntCols} searchPlaceholder="Search counts..." /></CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader><CardTitle>WMS Dispatch Packages ({packages?.length || 0})</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <div className="grid gap-2 sm:grid-cols-3">
              <Input value={pkgNo} onChange={(e) => setPkgNo(e.target.value)} placeholder="Package No (e.g. PKG-001)" />
              <Input value={pkgWeight} onChange={(e) => setPkgWeight(e.target.value)} placeholder="Weight (kg)" />
              <Button onClick={() => createPackage.mutate()} disabled={!pkgNo || createPackage.isPending}>+ Pack Parcel</Button>
            </div>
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
            <CardHeader><CardTitle>Putaway Tasks ({putaways?.length || 0})</CardTitle></CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div className="flex gap-2">
                <Input value={putQty} onChange={(e) => setPutQty(e.target.value)} placeholder="Putaway Qty" className="w-32" />
                <Button size="sm" onClick={() => createPutaway.mutate()} disabled={!warehouses?.length || !products?.items?.length || createPutaway.isPending}>
                  + New Putaway
                </Button>
              </div>
              <div className="space-y-1.5">
                {(putaways || []).slice(0, 8).map((pt) => (
                  <div key={pt.id} className="flex items-center justify-between rounded border px-2.5 py-1.5">
                    <span>Qty: <strong className="font-mono">{pt.qty}</strong> · {pt.status}</span>
                    {pt.status !== 'COMPLETED' && (
                      <Button size="sm" variant="outline" onClick={() => completePutaway.mutate(pt.id)}>Complete</Button>
                    )}
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle>QC Inspections ({inspections?.length || 0})</CardTitle></CardHeader>
            <CardContent className="space-y-1.5 text-xs">
              {(!inspections || inspections.length === 0) ? (
                <p className="text-muted-foreground">No quality inspections logged yet.</p>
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
