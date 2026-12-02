'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { FileText } from 'lucide-react';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { apiFetch } from '@/lib/api';

interface InvoiceRow {
  id: string;
  doc_no: string;
  invoice_type: string;
  invoice_date: string;
  currency: string;
  total_amount_txn: string;
  balance_due_txn: string;
  status: string;
}

interface OrderRow {
  id: string;
  doc_no: string;
  order_date: string;
  currency: string;
  total_txn: string;
  status: string;
}

export default function SalesPage() {
  const qc = useQueryClient();
  const [customerId, setCustomerId] = useState('');
  const [warehouseId, setWarehouseId] = useState('');
  const [productId, setProductId] = useState('');
  const [qty, setQty] = useState('1');
  const [unitPrice, setUnitPrice] = useState('1000.0000');
  const [err, setErr] = useState('');

  const { data: invoices } = useQuery({ queryKey: ['sales-invoices'], queryFn: () => apiFetch<InvoiceRow[]>('/sales/invoices') });
  const { data: orders } = useQuery({ queryKey: ['sales-orders'], queryFn: () => apiFetch<OrderRow[]>('/sales/orders') });
  const { data: customers } = useQuery({ queryKey: ['crm-customers'], queryFn: () => apiFetch<{ items: Array<{ id: string; name_en: string }> }>('/crm/customers?limit=50') });
  const { data: warehouses } = useQuery({ queryKey: ['wms-warehouses'], queryFn: () => apiFetch<Array<{ id: string; name_en: string }>>('/wms/warehouses') });
  const { data: products } = useQuery({ queryKey: ['mdm-products'], queryFn: () => apiFetch<{ items: Array<{ id: string; sku: string; name_en: string; sales_price: string }> }>('/mdm/products?limit=50') });

  const createSo = useMutation({
    mutationFn: () =>
      apiFetch('/sales/orders', {
        method: 'POST',
        body: JSON.stringify({
          customer_id: customerId || customers?.items[0]?.id,
          warehouse_id: warehouseId || warehouses?.[0]?.id,
          order_date: new Date().toISOString().slice(0, 10),
          currency: 'USD',
          fx_rate_to_base: '1.00000000',
          lines: [
            {
              product_id: productId || products?.items[0]?.id,
              qty,
              unit_price_txn: unitPrice,
              tax_rate_pct: '10.000',
            },
          ],
        }),
      }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['sales-orders'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const confirmSo = useMutation({
    mutationFn: (id: string) => apiFetch(`/sales/orders/${id}/confirm`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['sales-orders'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const postInv = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/sales/invoices/${id}/post`, { method: 'POST', idempotencyKey: crypto.randomUUID() }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['sales-invoices'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const soColumns: ColumnDef<OrderRow>[] = [
    { accessorKey: 'doc_no', header: 'SO No' },
    { accessorKey: 'order_date', header: 'Date' },
    { accessorKey: 'currency', header: 'CCY' },
    { accessorKey: 'total_txn', header: 'Total' },
    { accessorKey: 'status', header: 'Status' },
    {
      id: 'act',
      header: 'Workflow',
      cell: ({ row }) =>
        row.original.status === 'DRAFT' ? (
          <button
            onClick={() => confirmSo.mutate(row.original.id)}
            className="rounded bg-emerald-600 px-2 py-1 text-[11px] font-semibold text-white"
          >
            Confirm & Reserve
          </button>
        ) : null,
    },
  ];

  const invColumns: ColumnDef<InvoiceRow>[] = [
    { accessorKey: 'doc_no', header: 'Invoice No' },
    { accessorKey: 'invoice_type', header: 'Type' },
    { accessorKey: 'invoice_date', header: 'Date' },
    { accessorKey: 'currency', header: 'CCY' },
    { accessorKey: 'total_amount_txn', header: 'Total' },
    { accessorKey: 'balance_due_txn', header: 'Balance Due' },
    { accessorKey: 'status', header: 'Status' },
    {
      id: 'actions',
      header: 'Actions',
      cell: ({ row }) => (
        <div className="flex items-center gap-2">
          {row.original.status === 'DRAFT' && (
            <button
              onClick={() => postInv.mutate(row.original.id)}
              className="rounded bg-primary px-2 py-1 text-[11px] font-semibold text-primary-foreground"
            >
              Post GL
            </button>
          )}
          <a
            href={`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1'}/documents/tax-invoice/${row.original.id}/pdf`}
            target="_blank"
            rel="noreferrer"
            className="flex items-center gap-1 rounded border border-border px-2 py-1 text-[11px] hover:bg-muted"
          >
            <FileText className="h-3 w-3" /> PDF
          </a>
        </div>
      ),
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-bold">Sales & Tax Invoices (M06)</h1>
          <p className="text-xs text-muted-foreground">Quotations, Credit-Checked Sales Orders, Deliveries & GDT Bilingual Tax Invoices</p>
        </div>

        {err && <div className="rounded border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-700">{err}</div>}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            createSo.mutate();
          }}
          className="grid gap-3 rounded-xl border border-border bg-card p-4 sm:grid-cols-6"
        >
          <select value={customerId || customers?.items[0]?.id || ''} onChange={(e) => setCustomerId(e.target.value)} className="rounded border border-border bg-background px-2 py-1.5 text-xs">
            {customers?.items.map((c) => (
              <option key={c.id} value={c.id}>{c.name_en}</option>
            ))}
          </select>
          <select value={warehouseId || warehouses?.[0]?.id || ''} onChange={(e) => setWarehouseId(e.target.value)} className="rounded border border-border bg-background px-2 py-1.5 text-xs">
            {warehouses?.map((w) => (
              <option key={w.id} value={w.id}>{w.name_en}</option>
            ))}
          </select>
          <select
            value={productId || products?.items[0]?.id || ''}
            onChange={(e) => {
              setProductId(e.target.value);
              const found = products?.items.find((x) => x.id === e.target.value);
              if (found) setUnitPrice(found.sales_price);
            }}
            className="rounded border border-border bg-background px-2 py-1.5 text-xs"
          >
            {products?.items.map((p) => (
              <option key={p.id} value={p.id}>{p.sku} — {p.name_en}</option>
            ))}
          </select>
          <input value={qty} onChange={(e) => setQty(e.target.value)} placeholder="Qty" className="rounded border border-border bg-background px-2 py-1.5 text-xs" />
          <input value={unitPrice} onChange={(e) => setUnitPrice(e.target.value)} placeholder="Unit Price" className="rounded border border-border bg-background px-2 py-1.5 text-xs" />
          <button type="submit" className="rounded bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground">
            + New Sales Order
          </button>
        </form>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">Sales Orders</h2>
          <DataTable columns={soColumns} data={orders || []} searchPlaceholder="Search SO doc no..." />
        </div>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">Tax Invoices & Credit Notes</h2>
          <DataTable columns={invColumns} data={invoices || []} searchPlaceholder="Search invoice doc no..." />
        </div>
      </div>
    </ErpShell>
  );
}
