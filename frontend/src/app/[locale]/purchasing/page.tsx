'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { FilePlus2, ShoppingBag } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, Input, Modal, NativeSelect, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';
import { useBarcodeScanner } from '@/lib/use-barcode-scanner';

interface PoRow {
  id: string;
  doc_no: string;
  order_date: string;
  currency: string;
  total_txn: string;
  status: string;
}

interface BillRow {
  id: string;
  doc_no: string;
  bill_date: string;
  total_amount_txn: string;
  match_status: string;
  status: string;
}

export default function PurchasingPage() {
  const t = useTranslations('pages.purchasing');
  const tCommon = useTranslations('common');
  const locale = useLocale();
  const qc = useQueryClient();
  const [supplierId, setSupplierId] = useState('');
  const [warehouseId, setWarehouseId] = useState('');
  const [productId, setProductId] = useState('');
  const [qty, setQty] = useState('5');
  const [unitCost, setUnitCost] = useState('700.0000');
  const [poModalOpen, setPoModalOpen] = useState(false);
  const [scanMsg, setScanMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: pos } = useQuery({ queryKey: ['pur-orders'], queryFn: () => apiFetch<PoRow[]>('/purchasing/orders') });
  const { data: bills } = useQuery({ queryKey: ['pur-bills'], queryFn: () => apiFetch<BillRow[]>('/purchasing/bills') });
  const { data: rfqs } = useQuery({ queryKey: ['pur-rfqs'], queryFn: () => apiFetch<Array<{ id: string; doc_no: string; issue_date: string; status: string }>>('/purchasing/rfqs') });
  const { data: lcvs } = useQuery({ queryKey: ['pur-lcvs'], queryFn: () => apiFetch<Array<{ id: string; doc_no: string; allocation_method: string; total_landed_cost_base: string; status: string }>>('/purchasing/landed-costs') });
  const { data: purReturns } = useQuery({ queryKey: ['pur-returns'], queryFn: () => apiFetch<Array<{ id: string; doc_no: string; return_date: string; total_amount_base: string; status: string }>>('/purchasing/returns') });
  const { data: suppliers } = useQuery({ queryKey: ['pur-suppliers'], queryFn: () => apiFetch<Array<{ id: string; name_en: string; name_km: string }>>('/purchasing/suppliers') });
  const { data: warehouses } = useQuery({ queryKey: ['wms-warehouses'], queryFn: () => apiFetch<Array<{ id: string; name_en: string; name_km: string }>>('/wms/warehouses') });
  const { data: products } = useQuery({ queryKey: ['mdm-products'], queryFn: () => apiFetch<{ items: Array<{ id: string; sku: string; barcode?: string; name_en: string; name_km: string }> }>('/mdm/products?limit=100') });

  useBarcodeScanner({
    onScan: (code) => {
      const hit = products?.items.find((p) => p.barcode === code || p.sku.toLowerCase() === code.toLowerCase());
      if (hit) {
        setProductId(hit.id);
        setScanMsg(locale === 'km' ? `បានស្កេនទំនិញ: ${hit.sku}` : `Scanned item: ${hit.sku} — ${hit.name_en}`);
      } else {
        setScanMsg(locale === 'km' ? `រកមិនឃើញបាកូដ: ${code}` : `Scanned barcode not found: ${code}`);
      }
    },
  });

  const createRfq = useMutation({
    mutationFn: () =>
      apiFetch('/purchasing/rfqs', {
        method: 'POST',
        body: JSON.stringify({
          issue_date: new Date().toISOString().slice(0, 10),
          lines: [{ product_id: productId || products?.items[0]?.id, qty_requested: qty }],
        }),
      }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['pur-rfqs'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const postLcv = useMutation({
    mutationFn: (id: string) => apiFetch(`/purchasing/landed-costs/${id}/post`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['pur-lcvs'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const createPo = useMutation({
    mutationFn: () =>
      apiFetch('/purchasing/orders', {
        method: 'POST',
        body: JSON.stringify({
          supplier_id: supplierId || suppliers?.[0]?.id,
          warehouse_id: warehouseId || warehouses?.[0]?.id,
          order_date: new Date().toISOString().slice(0, 10),
          currency: 'USD',
          fx_rate_to_base: '1.00000000',
          lines: [{ product_id: productId || products?.items[0]?.id, qty, unit_cost_txn: unitCost, tax_rate_pct: '10.000' }],
        }),
      }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['pur-orders'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const postBill = useMutation({
    mutationFn: ({ id, override }: { id: string; override: boolean }) =>
      apiFetch(`/purchasing/bills/${id}/post?override_variance=${override}`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['pur-bills'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const createPurReturn = useMutation({
    mutationFn: () =>
      apiFetch('/purchasing/returns', {
        method: 'POST',
        body: JSON.stringify({
          supplier_id: supplierId || suppliers?.[0]?.id,
          warehouse_id: warehouseId || warehouses?.[0]?.id,
          return_date: new Date().toISOString().slice(0, 10),
          lines: [{ product_id: productId || products?.items[0]?.id, qty_returned: qty, unit_cost_base: unitCost }],
        }),
      }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['pur-returns'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const postPurReturn = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/purchasing/returns/${id}/post?warehouse_id=${warehouseId || warehouses?.[0]?.id}`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['pur-returns'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const approvePo = useMutation({
    mutationFn: (id: string) => apiFetch(`/purchasing/orders/${id}/approve`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['pur-orders'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const poColumns: ColumnDef<PoRow>[] = [
    { accessorKey: 'doc_no', header: t('poNo'), cell: ({ row }) => <span className="font-mono font-semibold">{row.original.doc_no}</span> },
    { accessorKey: 'order_date', header: tCommon('date') },
    { accessorKey: 'currency', header: tCommon('currency') },
    { accessorKey: 'total_txn', header: tCommon('total'), cell: ({ row }) => <span className="tabular">${Number(row.original.total_txn).toFixed(2)}</span> },
    { accessorKey: 'status', header: tCommon('status'), cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'actions',
      header: tCommon('actions'),
      cell: ({ row }) =>
        row.original.status === 'PENDING_APPROVAL' ? (
          <Button size="sm" variant="success" onClick={() => approvePo.mutate(row.original.id)}>
            {t('approveSod')}
          </Button>
        ) : null,
    },
  ];

  const billColumns: ColumnDef<BillRow>[] = [
    { accessorKey: 'doc_no', header: t('billNo'), cell: ({ row }) => <span className="font-mono font-semibold">{row.original.doc_no}</span> },
    { accessorKey: 'bill_date', header: tCommon('date') },
    { accessorKey: 'total_amount_txn', header: tCommon('total'), cell: ({ row }) => <span className="tabular">${Number(row.original.total_amount_txn).toFixed(2)}</span> },
    { accessorKey: 'match_status', header: t('threeWayMatch'), cell: ({ row }) => <StatusBadge status={row.original.match_status} /> },
    { accessorKey: 'status', header: tCommon('status'), cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'act',
      header: tCommon('actions'),
      cell: ({ row }) =>
        row.original.status === 'DRAFT' ? (
          <Button size="sm" variant="outline" onClick={() => postBill.mutate({ id: row.original.id, override: false })}>
            Post Bill
          </Button>
        ) : row.original.status === 'VARIANCE_HOLD' ? (
          <Button size="sm" variant="secondary" onClick={() => postBill.mutate({ id: row.original.id, override: true })}>
            Override Match
          </Button>
        ) : null,
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={ShoppingBag}
          title={t('title')}
          description={t('desc')}
          actions={
            <Button onClick={() => setPoModalOpen(true)}>
              <FilePlus2 className="size-4" />
              {t('createPo')}
            </Button>
          }
        />

        {err && <Alert tone="danger">{err}</Alert>}
        {scanMsg && <Alert tone="info">{scanMsg}</Alert>}

        <Modal open={poModalOpen} onClose={() => setPoModalOpen(false)} title={t('createPo')} size="lg">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createPo.mutate(undefined, { onSuccess: () => setPoModalOpen(false) });
            }}
            className="grid gap-4 sm:grid-cols-2"
          >
            {err && (
              <div className="sm:col-span-2">
                <Alert tone="danger">{err}</Alert>
              </div>
            )}
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">
                {locale === 'km' ? 'អ្នកផ្គត់ផ្គង់' : 'Supplier'}
              </label>
              <NativeSelect value={supplierId || suppliers?.[0]?.id || ''} onChange={(e) => setSupplierId(e.target.value)}>
                {suppliers?.map((s) => (
                  <option key={s.id} value={s.id}>
                    {locale === 'km' && s.name_km ? s.name_km : s.name_en}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">
                {locale === 'km' ? 'ឃ្លាំង' : 'Warehouse'}
              </label>
              <NativeSelect value={warehouseId || warehouses?.[0]?.id || ''} onChange={(e) => setWarehouseId(e.target.value)}>
                {warehouses?.map((w) => (
                  <option key={w.id} value={w.id}>
                    {locale === 'km' && w.name_km ? w.name_km : w.name_en}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <label className="text-xs font-medium text-muted-foreground">
                {locale === 'km' ? 'ផលិតផល' : 'Product / SKU'}
              </label>
              <NativeSelect value={productId || products?.items[0]?.id || ''} onChange={(e) => setProductId(e.target.value)}>
                {products?.items.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.sku} — {locale === 'km' && p.name_km ? p.name_km : p.name_en}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{tCommon('qty')}</label>
              <Input type="number" step="any" value={qty} onChange={(e) => setQty(e.target.value)} placeholder={tCommon('qty')} required />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{t('unitCost')} (USD)</label>
              <Input type="number" step="any" value={unitCost} onChange={(e) => setUnitCost(e.target.value)} placeholder={t('unitCost')} required />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4 sm:col-span-2">
              <Button type="button" variant="outline" onClick={() => setPoModalOpen(false)}>
                {locale === 'km' ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={createPo.isPending}>
                {createPo.isPending ? 'Saving...' : t('createPo')}
              </Button>
            </div>
          </form>
        </Modal>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('poTitle')}</h2>
          <DataTable columns={poColumns} data={pos || []} />
        </div>
        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('billsTitle')}</h2>
          <DataTable columns={billColumns} data={bills || []} />
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card className="p-4 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold">Requests for Quotation (RFQs)</h2>
              <Button size="sm" variant="outline" onClick={() => createRfq.mutate()} disabled={!products?.items?.length}>+ New RFQ</Button>
            </div>
            <DataTable
              columns={[
                { accessorKey: 'doc_no', header: 'RFQ No' },
                { accessorKey: 'issue_date', header: tCommon('date') },
                { accessorKey: 'status', header: tCommon('status'), cell: ({ row }) => <StatusBadge status={row.original.status} /> },
              ]}
              data={rfqs || []}
            />
          </Card>

          <Card className="p-4 space-y-3">
            <h2 className="text-sm font-semibold">Landed Cost Vouchers (PR-17)</h2>
            <DataTable
              columns={[
                { accessorKey: 'doc_no', header: 'LCV No' },
                { accessorKey: 'allocation_method', header: 'Method' },
                { accessorKey: 'total_landed_cost_base', header: 'Cost ($)' },
                { accessorKey: 'status', header: tCommon('status'), cell: ({ row }) => <StatusBadge status={row.original.status} /> },
                {
                  id: 'act',
                  header: tCommon('actions'),
                  cell: ({ row }) =>
                    row.original.status === 'DRAFT' ? (
                      <Button size="sm" variant="outline" onClick={() => postLcv.mutate(row.original.id)}>Post</Button>
                    ) : null,
                },
              ]}
              data={lcvs || []}
            />
          </Card>
        </div>

        <Card className="p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Purchase Returns to Suppliers</h2>
            <Button size="sm" variant="outline" onClick={() => createPurReturn.mutate()} disabled={!suppliers?.length || !products?.items?.length}>
              + Return Selected SKU
            </Button>
          </div>
          <DataTable
            columns={[
              { accessorKey: 'doc_no', header: 'Return No' },
              { accessorKey: 'return_date', header: tCommon('date') },
              { accessorKey: 'total_amount_base', header: 'Amount ($)' },
              { accessorKey: 'status', header: tCommon('status'), cell: ({ row }) => <StatusBadge status={row.original.status} /> },
              {
                id: 'act',
                header: tCommon('actions'),
                cell: ({ row }) =>
                  row.original.status === 'DRAFT' ? (
                    <Button size="sm" variant="outline" disabled={!warehouses?.length} onClick={() => postPurReturn.mutate(row.original.id)}>
                      Post Return
                    </Button>
                  ) : null,
              },
            ]}
            data={purReturns || []}
          />
        </Card>
      </div>
    </ErpShell>
  );
}
