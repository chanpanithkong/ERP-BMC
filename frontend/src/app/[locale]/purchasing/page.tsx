'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { apiFetch } from '@/lib/api';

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
  const qc = useQueryClient();
  const [supplierId, setSupplierId] = useState('');
  const [warehouseId, setWarehouseId] = useState('');
  const [productId, setProductId] = useState('');
  const [qty, setQty] = useState('5');
  const [unitCost, setUnitCost] = useState('700.0000');
  const [err, setErr] = useState('');

  const { data: pos } = useQuery({ queryKey: ['pur-orders'], queryFn: () => apiFetch<PoRow[]>('/purchasing/orders') });
  const { data: bills } = useQuery({ queryKey: ['pur-bills'], queryFn: () => apiFetch<BillRow[]>('/purchasing/bills') });
  const { data: suppliers } = useQuery({ queryKey: ['pur-suppliers'], queryFn: () => apiFetch<Array<{ id: string; name_en: string }>>('/purchasing/suppliers') });
  const { data: warehouses } = useQuery({ queryKey: ['wms-warehouses'], queryFn: () => apiFetch<Array<{ id: string; name_en: string }>>('/wms/warehouses') });
  const { data: products } = useQuery({ queryKey: ['mdm-products'], queryFn: () => apiFetch<{ items: Array<{ id: string; sku: string; name_en: string }> }>('/mdm/products?limit=50') });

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
          lines: [
            {
              product_id: productId || products?.items[0]?.id,
              qty,
              unit_cost_txn: unitCost,
              tax_rate_pct: '10.000',
            },
          ],
        }),
      }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['pur-orders'] });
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
    { accessorKey: 'doc_no', header: 'PO No' },
    { accessorKey: 'order_date', header: 'Date' },
    { accessorKey: 'currency', header: 'CCY' },
    { accessorKey: 'total_txn', header: 'Total' },
    { accessorKey: 'status', header: 'Status' },
    {
      id: 'actions',
      header: 'Actions',
      cell: ({ row }) =>
        row.original.status === 'PENDING_APPROVAL' ? (
          <button
            onClick={() => approvePo.mutate(row.original.id)}
            className="rounded bg-emerald-600 px-2 py-1 text-[11px] font-semibold text-white"
          >
            Approve (SoD)
          </button>
        ) : null,
    },
  ];

  const billColumns: ColumnDef<BillRow>[] = [
    { accessorKey: 'doc_no', header: 'Bill No' },
    { accessorKey: 'bill_date', header: 'Date' },
    { accessorKey: 'total_amount_txn', header: 'Total' },
    { accessorKey: 'match_status', header: '3-Way Match' },
    { accessorKey: 'status', header: 'Status' },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-bold">Purchasing & 3-Way Match (M07)</h1>
          <p className="text-xs text-muted-foreground">Purchase Orders, SoD Approval, GRN Intake & 3-Way Match Tolerance Control</p>
        </div>

        {err && <div className="rounded border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-700">{err}</div>}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            createPo.mutate();
          }}
          className="grid gap-3 rounded-xl border border-border bg-card p-4 sm:grid-cols-6"
        >
          <select value={supplierId || suppliers?.[0]?.id || ''} onChange={(e) => setSupplierId(e.target.value)} className="rounded border border-border bg-background px-2 py-1.5 text-xs">
            {suppliers?.map((s) => (
              <option key={s.id} value={s.id}>{s.name_en}</option>
            ))}
          </select>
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
          <input value={qty} onChange={(e) => setQty(e.target.value)} placeholder="Qty" className="rounded border border-border bg-background px-2 py-1.5 text-xs" />
          <input value={unitCost} onChange={(e) => setUnitCost(e.target.value)} placeholder="Unit Cost" className="rounded border border-border bg-background px-2 py-1.5 text-xs" />
          <button type="submit" className="rounded bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground">
            + Create PO
          </button>
        </form>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">Purchase Orders</h2>
          <DataTable columns={poColumns} data={pos || []} />
        </div>
        <div className="space-y-2">
          <h2 className="text-sm font-semibold">Supplier Bills (3-Way Match)</h2>
          <DataTable columns={billColumns} data={bills || []} />
        </div>
      </div>
    </ErpShell>
  );
}
