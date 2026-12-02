'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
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

const balCols: ColumnDef<BalanceRow>[] = [
  { accessorKey: 'product_id', header: 'Product ID' },
  { accessorKey: 'qty_on_hand', header: 'On Hand' },
  { accessorKey: 'qty_reserved', header: 'Reserved' },
  { accessorKey: 'qty_available', header: 'Available' },
  { accessorKey: 'wac_unit_cost', header: 'WAC Unit Cost ($)' },
];

const ledgerCols: ColumnDef<LedgerRow>[] = [
  { accessorKey: 'doc_no', header: 'Document' },
  { accessorKey: 'txn_type', header: 'Type' },
  { accessorKey: 'qty_delta', header: 'Qty Delta' },
  { accessorKey: 'unit_cost_base', header: 'Unit Cost' },
  { accessorKey: 'total_cost_base', header: 'Total Cost' },
  { accessorKey: 'running_qty_on_hand', header: 'Running On-Hand' },
  { accessorKey: 'posted_at', header: 'Posted At' },
];

export default function InventoryPage() {
  const qc = useQueryClient();
  const [warehouseId, setWarehouseId] = useState('');
  const [productId, setProductId] = useState('');
  const [qtyDelta, setQtyDelta] = useState('10');
  const [unitCost, setUnitCost] = useState('80.0000');
  const [err, setErr] = useState('');

  const { data: balances } = useQuery({ queryKey: ['inv-balances'], queryFn: () => apiFetch<BalanceRow[]>('/inventory/balances') });
  const { data: ledger } = useQuery({ queryKey: ['inv-ledger'], queryFn: () => apiFetch<LedgerRow[]>('/inventory/ledger') });
  const { data: warehouses } = useQuery({ queryKey: ['wms-warehouses'], queryFn: () => apiFetch<Array<{ id: string; name_en: string }>>('/wms/warehouses') });
  const { data: products } = useQuery({ queryKey: ['mdm-products'], queryFn: () => apiFetch<{ items: Array<{ id: string; sku: string; name_en: string }> }>('/mdm/products?limit=50') });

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

  return (
    <ErpShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-bold">Inventory & Warehouse Management (M09–M10)</h1>
          <p className="text-xs text-muted-foreground">FIFO / WAC Perpetual Valuation, Row-Locked Reservations & Immutable Stock Ledger</p>
        </div>

        {err && <div className="rounded border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-700">{err}</div>}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            adjustStock.mutate();
          }}
          className="grid gap-3 rounded-xl border border-border bg-card p-4 sm:grid-cols-5"
        >
          <select value={warehouseId || warehouses?.[0]?.id || ''} onChange={(e) => setWarehouseId(e.target.value)} className="rounded border border-border bg-background px-2 py-1.5 text-xs">
            {warehouses?.map((w) => (
              <option key={w.id} value={w.id}>{w.name_en}</option>
            ))}
          </select>
          <select value={productId || products?.items[0]?.id || ''} onChange={(e) => setProductId(e.target.value)} className="rounded border border-border bg-background px-2 py-1.5 text-xs">
            {products?.items.map((p) => (
              <option key={p.id} value={p.id}>{p.sku} — {p.name_en}</option>
            ))}
          </select>
          <input value={qtyDelta} onChange={(e) => setQtyDelta(e.target.value)} placeholder="Qty (+/-)" className="rounded border border-border bg-background px-2 py-1.5 text-xs" />
          <input value={unitCost} onChange={(e) => setUnitCost(e.target.value)} placeholder="Unit Cost ($)" className="rounded border border-border bg-background px-2 py-1.5 text-xs" />
          <button type="submit" className="rounded bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground">
            Post Stock Adjustment
          </button>
        </form>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">Stock Balances</h2>
          <DataTable columns={balCols} data={balances || []} />
        </div>
        <div className="space-y-2">
          <h2 className="text-sm font-semibold">Immutable Stock Ledger</h2>
          <DataTable columns={ledgerCols} data={ledger || []} />
        </div>
      </div>
    </ErpShell>
  );
}
