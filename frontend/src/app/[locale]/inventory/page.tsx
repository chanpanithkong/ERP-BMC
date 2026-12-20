'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Package, Plus } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, Modal, NativeSelect, PageHeader } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';
import { useBarcodeScanner } from '@/lib/use-barcode-scanner';

interface BalanceRow {
  warehouse_id: string;
  product_id: string;
  qty_on_hand: string;
  qty_reserved: string;
  qty_available: string;
  wac_unit_cost: string;
}

interface LedgerRow {
  id: string;
  doc_no: string;
  txn_type: string;
  qty_delta: string;
  unit_cost_base: string;
  total_cost_base: string;
  running_qty_on_hand: string;
  posted_at: string;
}

interface LotRow {
  id: string;
  sku: string;
  product_name: string;
  lot_no: string;
  serial_no: string;
  expiry_date: string | null;
  remaining_qty: string;
  unit_cost_base: string;
}

interface ReorderRow {
  product_id: string;
  sku: string;
  name_en: string;
  available_qty: string;
  reorder_point: string;
  reorder_qty: string;
}

export default function InventoryPage() {
  const t = useTranslations('pages.inventory');
  const tCommon = useTranslations('common');
  const locale = useLocale();
  const qc = useQueryClient();
  const [warehouseId, setWarehouseId] = useState('');
  const [productId, setProductId] = useState('');
  const [qtyDelta, setQtyDelta] = useState('10');
  const [unitCost, setUnitCost] = useState('80.0000');
  const [adjModalOpen, setAdjModalOpen] = useState(false);
  const [scanMsg, setScanMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: balances } = useQuery({ queryKey: ['inv-balances'], queryFn: () => apiFetch<BalanceRow[]>('/inventory/balances') });
  const { data: ledger } = useQuery({ queryKey: ['inv-ledger'], queryFn: () => apiFetch<LedgerRow[]>('/inventory/ledger') });
  const { data: valuation } = useQuery({ queryKey: ['inv-valuation'], queryFn: () => apiFetch<{ total_valuation_base: string }>('/inventory/valuation') });
  const { data: lots } = useQuery({ queryKey: ['inv-lots'], queryFn: () => apiFetch<LotRow[]>('/inventory/lots') });
  const { data: reorder } = useQuery({ queryKey: ['inv-reorder'], queryFn: () => apiFetch<ReorderRow[]>('/inventory/reorder') });
  const { data: reservations } = useQuery({ queryKey: ['inv-resv'], queryFn: () => apiFetch<Array<{ id: string; product_id: string; source_type: string; qty_reserved: string; status: string }>>('/inventory/reservations') });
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

  const adjustStock = useMutation({
    mutationFn: () =>
      apiFetch('/inventory/adjustments', {
        method: 'POST',
        body: JSON.stringify({
          warehouse_id: warehouseId || warehouses?.[0]?.id,
          product_id: productId || products?.items[0]?.id,
          qty_delta: qtyDelta,
          unit_cost_base: unitCost,
          reason_code: 'OPENING',
        }),
      }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['inv-balances'] });
      qc.invalidateQueries({ queryKey: ['inv-ledger'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const balCols: ColumnDef<BalanceRow>[] = [
    { accessorKey: 'product_id', header: t('productId') },
    { accessorKey: 'qty_on_hand', header: t('onHand') },
    { accessorKey: 'qty_reserved', header: t('reserved') },
    { accessorKey: 'qty_available', header: t('available') },
    { accessorKey: 'wac_unit_cost', header: t('wacCost') },
  ];

  const ledgerCols: ColumnDef<LedgerRow>[] = [
    { accessorKey: 'doc_no', header: t('document') },
    { accessorKey: 'txn_type', header: tCommon('status') },
    { accessorKey: 'qty_delta', header: t('qtyDelta') },
    { accessorKey: 'unit_cost_base', header: t('unitCostCol') },
    { accessorKey: 'total_cost_base', header: t('totalCost') },
    { accessorKey: 'running_qty_on_hand', header: t('runningOnHand') },
    { accessorKey: 'posted_at', header: t('postedAt') },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={Package}
          title={t('title')}
          description={t('desc')}
          actions={
            <div className="flex flex-wrap items-center gap-2">
              {valuation && (
                <Badge tone="info" className="h-7 px-3 font-mono text-xs">
                  Total Valuation: ${Number(valuation.total_valuation_base).toLocaleString()}
                </Badge>
              )}
              <Button onClick={() => setAdjModalOpen(true)}>
                <Plus className="size-4" />
                {t('postAdj')}
              </Button>
            </div>
          }
        />

        {err && <Alert tone="danger">{err}</Alert>}
        {scanMsg && <Alert tone="info">{scanMsg}</Alert>}

        <Modal open={adjModalOpen} onClose={() => setAdjModalOpen(false)} title={t('postAdj')} size="lg">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              adjustStock.mutate(undefined, { onSuccess: () => setAdjModalOpen(false) });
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
            <div className="space-y-1.5">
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
              <label className="text-xs font-medium text-muted-foreground">{t('qtyDelta')}</label>
              <Input type="number" step="any" value={qtyDelta} onChange={(e) => setQtyDelta(e.target.value)} placeholder={t('qtyDelta')} required />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{t('unitCost')} (USD)</label>
              <Input type="number" step="any" value={unitCost} onChange={(e) => setUnitCost(e.target.value)} placeholder={t('unitCost')} required />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4 sm:col-span-2">
              <Button type="button" variant="outline" onClick={() => setAdjModalOpen(false)}>
                {locale === 'km' ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={adjustStock.isPending}>
                {adjustStock.isPending ? 'Saving...' : t('postAdj')}
              </Button>
            </div>
          </form>
        </Modal>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('balancesTitle')}</h2>
          <DataTable columns={balCols} data={balances || []} />
        </div>
        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('ledgerTitle')}</h2>
          <DataTable columns={ledgerCols} data={ledger || []} />
        </div>

        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader><CardTitle>FIFO / Batch Lots</CardTitle></CardHeader>
            <CardContent className="space-y-1.5 text-xs">
              {(!lots || lots.length === 0) ? (
                <p className="text-muted-foreground">No active cost lots.</p>
              ) : (
                lots.slice(0, 12).map((l) => (
                  <div key={l.id} className="flex items-center justify-between rounded border px-2.5 py-1.5">
                    <span>
                      <span className="font-mono font-semibold">{l.sku}</span> — Lot {l.lot_no}
                    </span>
                    <span className="font-mono tabular-nums">
                      {l.remaining_qty} @ ${l.unit_cost_base}
                    </span>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle>Reorder Alerts</CardTitle></CardHeader>
            <CardContent className="space-y-1.5 text-xs">
              {(!reorder || reorder.length === 0) ? (
                <p className="text-muted-foreground">All stocked SKUs are above reorder point.</p>
              ) : (
                reorder.map((r) => (
                  <div key={r.product_id} className="flex items-center justify-between rounded border border-amber-500/30 bg-amber-500/5 px-2.5 py-1.5">
                    <span>
                      <span className="font-mono font-semibold">{r.sku}</span> — {r.name_en}
                    </span>
                    <Badge tone="warning">
                      Avail {r.available_qty} / Min {r.reorder_point} (Order {r.reorder_qty})
                    </Badge>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader><CardTitle>Active Stock Reservations ({reservations?.length || 0})</CardTitle></CardHeader>
          <CardContent className="grid gap-2 sm:grid-cols-3 text-xs">
            {(!reservations || reservations.length === 0) ? (
              <p className="text-muted-foreground">No active stock reservations.</p>
            ) : (
              reservations.slice(0, 9).map((r) => (
                <div key={r.id} className="flex items-center justify-between rounded border px-2.5 py-1.5">
                  <span className="font-mono">{r.source_type}</span>
                  <Badge tone="info">{r.qty_reserved} · {r.status}</Badge>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      </div>
    </ErpShell>
  );
}
