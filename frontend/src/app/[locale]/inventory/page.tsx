'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Package } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, Input, NativeSelect, PageHeader } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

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

export default function InventoryPage() {
  const t = useTranslations('pages.inventory');
  const tCommon = useTranslations('common');
  const locale = useLocale();
  const qc = useQueryClient();
  const [warehouseId, setWarehouseId] = useState('');
  const [productId, setProductId] = useState('');
  const [qtyDelta, setQtyDelta] = useState('10');
  const [unitCost, setUnitCost] = useState('80.0000');
  const [err, setErr] = useState('');

  const { data: balances } = useQuery({ queryKey: ['inv-balances'], queryFn: () => apiFetch<BalanceRow[]>('/inventory/balances') });
  const { data: ledger } = useQuery({ queryKey: ['inv-ledger'], queryFn: () => apiFetch<LedgerRow[]>('/inventory/ledger') });
  const { data: warehouses } = useQuery({ queryKey: ['wms-warehouses'], queryFn: () => apiFetch<Array<{ id: string; name_en: string; name_km: string }>>('/wms/warehouses') });
  const { data: products } = useQuery({ queryKey: ['mdm-products'], queryFn: () => apiFetch<{ items: Array<{ id: string; sku: string; name_en: string; name_km: string }> }>('/mdm/products?limit=50') });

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
        <PageHeader icon={Package} title={t('title')} description={t('desc')} />

        {err && <Alert tone="danger">{err}</Alert>}

        <Card className="p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              adjustStock.mutate();
            }}
            className="grid gap-3 sm:grid-cols-5"
          >
            <NativeSelect value={warehouseId || warehouses?.[0]?.id || ''} onChange={(e) => setWarehouseId(e.target.value)}>
              {warehouses?.map((w) => (
                <option key={w.id} value={w.id}>
                  {locale === 'km' && w.name_km ? w.name_km : w.name_en}
                </option>
              ))}
            </NativeSelect>
            <NativeSelect value={productId || products?.items[0]?.id || ''} onChange={(e) => setProductId(e.target.value)}>
              {products?.items.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.sku} — {locale === 'km' && p.name_km ? p.name_km : p.name_en}
                </option>
              ))}
            </NativeSelect>
            <Input value={qtyDelta} onChange={(e) => setQtyDelta(e.target.value)} placeholder={t('qtyDelta')} />
            <Input value={unitCost} onChange={(e) => setUnitCost(e.target.value)} placeholder={t('unitCost')} />
            <Button type="submit">{t('postAdj')}</Button>
          </form>
        </Card>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('balancesTitle')}</h2>
          <DataTable columns={balCols} data={balances || []} />
        </div>
        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('ledgerTitle')}</h2>
          <DataTable columns={ledgerCols} data={ledger || []} />
        </div>
      </div>
    </ErpShell>
  );
}
