'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { FileText, ShoppingCart } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, Input, NativeSelect, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { apiFetch, getTaxInvoicePdfUrl } from '@/lib/api';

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
  const t = useTranslations('pages.sales');
  const tCommon = useTranslations('common');
  const locale = useLocale();
  const qc = useQueryClient();
  const [customerId, setCustomerId] = useState('');
  const [warehouseId, setWarehouseId] = useState('');
  const [productId, setProductId] = useState('');
  const [qty, setQty] = useState('1');
  const [unitPrice, setUnitPrice] = useState('1000.0000');
  const [err, setErr] = useState('');

  const { data: invoices } = useQuery({ queryKey: ['sales-invoices'], queryFn: () => apiFetch<InvoiceRow[]>('/sales/invoices') });
  const { data: orders } = useQuery({ queryKey: ['sales-orders'], queryFn: () => apiFetch<OrderRow[]>('/sales/orders') });
  const { data: returns } = useQuery({ queryKey: ['sales-returns'], queryFn: () => apiFetch<Array<{ id: string; doc_no: string; return_date: string; reason: string; total_refund_txn: string; status: string }>>('/sales/returns') });
  const { data: customers } = useQuery({ queryKey: ['crm-customers'], queryFn: () => apiFetch<{ items: Array<{ id: string; name_en: string; name_km: string }> }>('/crm/customers?limit=50') });
  const { data: warehouses } = useQuery({ queryKey: ['wms-warehouses'], queryFn: () => apiFetch<Array<{ id: string; name_en: string; name_km: string }>>('/wms/warehouses') });
  const { data: products } = useQuery({ queryKey: ['mdm-products'], queryFn: () => apiFetch<{ items: Array<{ id: string; sku: string; name_en: string; name_km: string; sales_price: string }> }>('/mdm/products?limit=50') });

  const createReturn = useMutation({
    mutationFn: () =>
      apiFetch('/sales/returns', {
        method: 'POST',
        body: JSON.stringify({
          customer_id: customerId || customers?.items[0]?.id,
          warehouse_id: warehouseId || warehouses?.[0]?.id,
          return_date: new Date().toISOString().slice(0, 10),
          reason: 'Customer Return',
          lines: [{ product_id: productId || products?.items[0]?.id, qty_returned: qty, unit_price_txn: unitPrice }],
        }),
      }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['sales-returns'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const postReturn = useMutation({
    mutationFn: (id: string) => apiFetch(`/sales/returns/${id}/post`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['sales-returns'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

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
          lines: [{ product_id: productId || products?.items[0]?.id, qty, unit_price_txn: unitPrice, tax_rate_pct: '10.000' }],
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
    mutationFn: (id: string) => apiFetch(`/sales/invoices/${id}/post`, { method: 'POST', idempotencyKey: crypto.randomUUID() }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['sales-invoices'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const soColumns: ColumnDef<OrderRow>[] = [
    { accessorKey: 'doc_no', header: t('soNo'), cell: ({ row }) => <span className="font-mono font-semibold">{row.original.doc_no}</span> },
    { accessorKey: 'order_date', header: tCommon('date') },
    { accessorKey: 'currency', header: tCommon('currency') },
    { accessorKey: 'total_txn', header: tCommon('total'), cell: ({ row }) => <span className="tabular">${Number(row.original.total_txn).toFixed(2)}</span> },
    { accessorKey: 'status', header: tCommon('status'), cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'act',
      header: t('workflow'),
      cell: ({ row }) =>
        row.original.status === 'DRAFT' ? (
          <Button size="sm" variant="success" onClick={() => confirmSo.mutate(row.original.id)}>
            {t('confirmReserve')}
          </Button>
        ) : null,
    },
  ];

  const invColumns: ColumnDef<InvoiceRow>[] = [
    { accessorKey: 'doc_no', header: t('invNo'), cell: ({ row }) => <span className="font-mono font-semibold">{row.original.doc_no}</span> },
    { accessorKey: 'invoice_type', header: 'Type' },
    { accessorKey: 'invoice_date', header: tCommon('date') },
    { accessorKey: 'currency', header: tCommon('currency') },
    { accessorKey: 'total_amount_txn', header: tCommon('total'), cell: ({ row }) => <span className="tabular">{row.original.total_amount_txn}</span> },
    { accessorKey: 'balance_due_txn', header: t('balanceDue'), cell: ({ row }) => <span className="tabular">{row.original.balance_due_txn}</span> },
    { accessorKey: 'status', header: tCommon('status'), cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'actions',
      header: tCommon('actions'),
      cell: ({ row }) => (
        <div className="flex items-center gap-2">
          {row.original.status === 'DRAFT' && (
            <Button size="sm" onClick={() => postInv.mutate(row.original.id)}>
              {t('postGl')}
            </Button>
          )}
          <a
            href={getTaxInvoicePdfUrl(row.original.id)}
            target="_blank"
            rel="noreferrer"
            className="inline-flex h-8 items-center gap-1 rounded-md border bg-card px-3 text-xs font-medium hover:bg-accent"
          >
            <FileText className="size-3.5" /> {t('pdf')}
          </a>
        </div>
      ),
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader icon={ShoppingCart} title={t('title')} description={t('desc')} />

        {err && <Alert tone="danger">{err}</Alert>}

        <Card className="p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createSo.mutate();
            }}
            className="grid gap-3 sm:grid-cols-6"
          >
            <NativeSelect value={customerId || customers?.items[0]?.id || ''} onChange={(e) => setCustomerId(e.target.value)}>
              {customers?.items.map((c) => (
                <option key={c.id} value={c.id}>
                  {locale === 'km' && c.name_km ? c.name_km : c.name_en}
                </option>
              ))}
            </NativeSelect>
            <NativeSelect value={warehouseId || warehouses?.[0]?.id || ''} onChange={(e) => setWarehouseId(e.target.value)}>
              {warehouses?.map((w) => (
                <option key={w.id} value={w.id}>
                  {locale === 'km' && w.name_km ? w.name_km : w.name_en}
                </option>
              ))}
            </NativeSelect>
            <NativeSelect
              value={productId || products?.items[0]?.id || ''}
              onChange={(e) => {
                setProductId(e.target.value);
                const found = products?.items.find((x) => x.id === e.target.value);
                if (found) setUnitPrice(found.sales_price);
              }}
            >
              {products?.items.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.sku} — {locale === 'km' && p.name_km ? p.name_km : p.name_en}
                </option>
              ))}
            </NativeSelect>
            <Input value={qty} onChange={(e) => setQty(e.target.value)} placeholder={tCommon('qty')} />
            <Input value={unitPrice} onChange={(e) => setUnitPrice(e.target.value)} placeholder={t('unitPrice')} />
            <Button type="submit">{t('newSo')}</Button>
          </form>
        </Card>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('ordersTitle')}</h2>
          <DataTable columns={soColumns} data={orders || []} />
        </div>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('invoicesTitle')}</h2>
          <DataTable columns={invColumns} data={invoices || []} />
        </div>

        <Card className="p-4 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Sales Returns (PR-03 Stock + GL Reversal)</h2>
            <Button size="sm" variant="outline" onClick={() => createReturn.mutate()} disabled={!customers?.items?.length || !products?.items?.length}>+ Create Return</Button>
          </div>
          <DataTable
            columns={[
              { accessorKey: 'doc_no', header: 'Return No' },
              { accessorKey: 'return_date', header: tCommon('date') },
              { accessorKey: 'reason', header: 'Reason' },
              { accessorKey: 'total_refund_txn', header: tCommon('total') },
              { accessorKey: 'status', header: tCommon('status'), cell: ({ row }) => <StatusBadge status={row.original.status} /> },
              {
                id: 'act',
                header: tCommon('actions'),
                cell: ({ row }) =>
                  row.original.status === 'DRAFT' ? (
                    <Button size="sm" variant="success" onClick={() => postReturn.mutate(row.original.id)}>Post Return</Button>
                  ) : null,
              },
            ]}
            data={returns || []}
          />
        </Card>
      </div>
    </ErpShell>
  );
}
