'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { CheckCircle2, ExternalLink, Plus, RefreshCw, RotateCcw, Trash2 } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, Input, Modal, PageHeader, Select, StatusBadge } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch } from '@/lib/api';

interface ReturnRow {
  id: string;
  doc_no: string;
  return_date: string;
  reason?: string;
  total_refund_txn?: string;
  total_amount_base?: string;
  status: string;
}

interface ReturnLineDraft {
  product_id: string;
  qty_returned: string;
  unit_price: string;
}

export function ReturnsWorkspace({
  mode,
  initialCreateOpen = false,
}: {
  mode: 'sales' | 'purchasing';
  initialCreateOpen?: boolean;
}) {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const isSales = mode === 'sales';

  const [showCreate, setShowCreate] = useState(initialCreateOpen);
  const [partnerId, setPartnerId] = useState('');
  const [warehouseId, setWarehouseId] = useState('');
  const [returnDate, setReturnDate] = useState(new Date().toISOString().slice(0, 10));
  const [reason, setReason] = useState(isSales ? 'Customer Return' : 'Damaged / Vendor Return');
  const [lines, setLines] = useState<ReturnLineDraft[]>([{ product_id: '', qty_returned: '1', unit_price: '50.00' }]);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const endpoint = isSales ? '/sales/returns' : '/purchasing/returns';
  const routePrefix = isSales ? '/sales/returns' : '/purchasing/returns';

  const { data: rows = [], isLoading, refetch } = useQuery({
    queryKey: ['returns-list', mode],
    queryFn: () => apiFetch<ReturnRow[]>(endpoint),
  });

  const { data: customersRaw } = useQuery({
    queryKey: ['ret-customers'],
    queryFn: () => apiFetch<{ items: Array<{ id: string; name_en: string }> }>('/crm/customers?limit=200'),
    enabled: isSales,
  });
  const { data: suppliers = [] } = useQuery({
    queryKey: ['ret-suppliers'],
    queryFn: () => apiFetch<Array<{ id: string; name_en: string }>>('/purchasing/suppliers'),
    enabled: !isSales,
  });
  const { data: warehouses = [] } = useQuery({
    queryKey: ['ret-warehouses'],
    queryFn: () => apiFetch<Array<{ id: string; code: string; name_en: string }>>('/wms/warehouses'),
  });
  const { data: productsRaw } = useQuery({
    queryKey: ['ret-products'],
    queryFn: () => apiFetch<{ items: Array<{ id: string; sku: string; name_en: string }> }>('/mdm/products?limit=200'),
  });

  const partners = isSales ? customersRaw?.items || [] : suppliers;
  const products = productsRaw?.items || [];

  const createRet = useMutation({
    mutationFn: () => {
      const pid = partnerId || partners[0]?.id;
      const wid = warehouseId || warehouses[0]?.id;
      if (isSales) {
        return apiFetch<{ doc_no: string }>('/sales/returns', {
          method: 'POST',
          body: JSON.stringify({
            customer_id: pid,
            warehouse_id: wid,
            return_date: returnDate,
            reason,
            lines: lines.map((l) => ({
              product_id: l.product_id || products[0]?.id,
              qty_returned: l.qty_returned,
              unit_price_txn: l.unit_price,
            })),
          }),
        });
      }
      return apiFetch<{ doc_no: string }>('/purchasing/returns', {
        method: 'POST',
        body: JSON.stringify({
          supplier_id: pid,
          warehouse_id: wid,
          return_date: returnDate,
          lines: lines.map((l) => ({
            product_id: l.product_id || products[0]?.id,
            qty_returned: l.qty_returned,
            unit_cost_base: l.unit_price,
          })),
        }),
      });
    },
    onSuccess: (res) => {
      setErr('');
      setMsg(`Return ${res.doc_no} created.`);
      setShowCreate(false);
      qc.invalidateQueries({ queryKey: ['returns-list', mode] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const postRet = useMutation({
    mutationFn: (id: string) => {
      const wid = warehouseId || warehouses[0]?.id;
      const url = isSales ? `/sales/returns/${id}/post` : `/purchasing/returns/${id}/post?warehouse_id=${wid}`;
      return apiFetch(url, { method: 'POST', body: JSON.stringify({}) });
    },
    onSuccess: () => {
      setErr('');
      setMsg('Return posted cleanly to Inventory & General Ledger.');
      qc.invalidateQueries({ queryKey: ['returns-list', mode] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const columns: ColumnDef<ReturnRow>[] = [
    { accessorKey: 'doc_no', header: 'Return No', cell: ({ row }) => <span className="font-mono font-semibold">{row.original.doc_no}</span> },
    { accessorKey: 'return_date', header: 'Date' },
    {
      id: 'amt',
      header: 'Total (USD)',
      cell: ({ row }) => <span className="tabular">${Number(row.original.total_refund_txn ?? row.original.total_amount_base ?? 0).toFixed(2)}</span>,
    },
    { accessorKey: 'status', header: 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'act',
      header: 'Actions',
      cell: ({ row }) => (
        <div className="flex gap-1.5">
          <Link
            href={`${routePrefix}/${row.original.id}`}
            className="inline-flex h-7 items-center gap-1 rounded-md border bg-card px-2 text-xs font-medium hover:bg-accent"
          >
            <ExternalLink className="size-3" />
            Detail
          </Link>
          {row.original.status === 'DRAFT' && (
            <Button size="xs" variant="success" onClick={() => postRet.mutate(row.original.id)}>
              <CheckCircle2 className="size-3" />
              Post Return
            </Button>
          )}
        </div>
      ),
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={RotateCcw}
          title={isSales ? (isKm ? 'ការបង្វិលទំនិញលក់ (UI-SAL-05)' : 'Sales Returns (UI-SAL-05)') : isKm ? 'ការបង្វិលទំនិញទិញ (UI-PUR-06)' : 'Purchase Returns (UI-PUR-06)'}
          description={isSales ? 'Process customer credit returns, restore warehouse stock, and post GL PR-03' : 'Issue vendor debit returns, deduct warehouse stock, and reverse GRNI/AP'}
          actions={
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={() => refetch()}>
                <RefreshCw className="size-3.5" />
                Refresh
              </Button>
              <Button size="sm" onClick={() => setShowCreate((v) => !v)}>
                <Plus className="size-3.5" />
                New Return
              </Button>
            </div>
          }
        />
        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Modal
          open={showCreate}
          onClose={() => setShowCreate(false)}
          title={isSales ? (isKm ? 'បង្កើតការបង្វិលទំនិញលក់ថ្មី' : 'Create Multi-Line Sales Return') : (isKm ? 'បង្កើតការបង្វិលទំនិញទិញថ្មី' : 'Create Multi-Line Purchase Return')}
          size="xl"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createRet.mutate();
            }}
            className="space-y-4"
          >
            {err && <Alert tone="danger">{err}</Alert>}
              <div className="grid gap-3 md:grid-cols-4">
                <div className="space-y-1">
                  <label className="text-xs text-muted-foreground">{isSales ? 'Customer *' : 'Supplier *'}</label>
                  <Select value={partnerId || partners[0]?.id || ''} onChange={setPartnerId} options={partners.map((p) => ({ value: p.id, label: p.name_en }))} />
                </div>
                <div className="space-y-1">
                  <label className="text-xs text-muted-foreground">Warehouse *</label>
                  <Select value={warehouseId || warehouses[0]?.id || ''} onChange={setWarehouseId} options={warehouses.map((w) => ({ value: w.id, label: `${w.code} — ${w.name_en}` }))} />
                </div>
                <div className="space-y-1">
                  <label className="text-xs text-muted-foreground">Return Date *</label>
                  <Input type="date" required value={returnDate} onChange={(e) => setReturnDate(e.target.value)} />
                </div>
                {isSales && (
                  <div className="space-y-1">
                    <label className="text-xs text-muted-foreground">Reason</label>
                    <Input value={reason} onChange={(e) => setReason(e.target.value)} />
                  </div>
                )}
              </div>

              <div className="space-y-2 rounded-lg border p-3">
                <div className="flex justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Returned Items</span>
                  <Button type="button" size="xs" variant="outline" onClick={() => setLines((prev) => [...prev, { product_id: '', qty_returned: '1', unit_price: '50' }])}>
                    <Plus className="size-3" />
                    Add Line
                  </Button>
                </div>
                {lines.map((ln, idx) => (
                  <div key={idx} className="grid gap-2 md:grid-cols-12 items-end">
                    <div className="md:col-span-6">
                      <label className="text-[11px] text-muted-foreground">Product</label>
                      <Select
                        value={ln.product_id || products[0]?.id || ''}
                        onChange={(v) => setLines((prev) => prev.map((r, i) => (i === idx ? { ...r, product_id: v } : r)))}
                        options={products.map((p) => ({ value: p.id, label: `${p.sku} — ${p.name_en}` }))}
                      />
                    </div>
                    <div className="md:col-span-2">
                      <label className="text-[11px] text-muted-foreground">Qty Returned</label>
                      <Input type="number" step="any" value={ln.qty_returned} onChange={(e) => setLines((prev) => prev.map((r, i) => (i === idx ? { ...r, qty_returned: e.target.value } : r)))} />
                    </div>
                    <div className="md:col-span-3">
                      <label className="text-[11px] text-muted-foreground">{isSales ? 'Unit Refund Price' : 'Unit Cost Base'}</label>
                      <Input type="number" step="any" value={ln.unit_price} onChange={(e) => setLines((prev) => prev.map((r, i) => (i === idx ? { ...r, unit_price: e.target.value } : r)))} />
                    </div>
                    <div className="md:col-span-1 flex justify-end">
                      <Button type="button" size="xs" variant="destructive" disabled={lines.length <= 1} onClick={() => setLines((prev) => prev.filter((_, i) => i !== idx))}>
                        <Trash2 className="size-3" />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>

              <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
                <Button type="button" variant="outline" onClick={() => setShowCreate(false)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={createRet.isPending}>
                  Save Return
                </Button>
              </div>
            </form>
        </Modal>

        {isLoading ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">Loading returns...</Card>
        ) : (
          <DataTable columns={columns} data={rows} />
        )}
      </div>
    </ErpShell>
  );
}
