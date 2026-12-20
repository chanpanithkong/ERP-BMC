'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { CheckCircle2, ExternalLink, FileSpreadsheet, Plus, RefreshCw, ShieldAlert, Trash2 } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, Modal, PageHeader, Select, StatusBadge } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch } from '@/lib/api';

interface BillRow {
  id: string;
  doc_no: string;
  supplier_id: string;
  bill_date: string;
  total_amount_base?: string;
  total_amount_txn?: string;
  match_status: string;
  status: string;
}

interface BillLineDraft {
  product_id: string;
  description: string;
  qty: string;
  unit_cost_txn: string;
  tax_rate_pct: string;
}

export default function PayablesBillsPage() {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);
  const [supplierId, setSupplierId] = useState('');
  const [poId, setPoId] = useState('');
  const [grnId, setGrnId] = useState('');
  const [billDate, setBillDate] = useState(new Date().toISOString().slice(0, 10));
  const [lines, setLines] = useState<BillLineDraft[]>([
    { product_id: '', description: 'Supplier merchandise invoice', qty: '1', unit_cost_txn: '100.00', tax_rate_pct: '10' },
  ]);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: bills = [], isLoading, refetch } = useQuery({
    queryKey: ['ap-bills-list'],
    queryFn: () => apiFetch<BillRow[]>('/payables/bills'),
  });
  const { data: suppliers = [] } = useQuery({
    queryKey: ['pur-suppliers-ap'],
    queryFn: () => apiFetch<Array<{ id: string; name_en: string }>>('/purchasing/suppliers'),
  });
  const { data: pos = [] } = useQuery({
    queryKey: ['pur-pos-ap'],
    queryFn: () => apiFetch<Array<{ id: string; doc_no: string; status: string }>>('/purchasing/orders'),
  });
  const { data: rawGrns } = useQuery({
    queryKey: ['pur-grns-ap'],
    queryFn: () => apiFetch<Array<{ id: string; doc_no: string }> | { items: Array<{ id: string; doc_no: string }> }>('/purchasing/goods-receipts'),
  });
  const grns = Array.isArray(rawGrns) ? rawGrns : rawGrns?.items || [];
  const { data: productsRaw } = useQuery({
    queryKey: ['mdm-products-ap'],
    queryFn: () => apiFetch<{ items: Array<{ id: string; sku: string; name_en: string; standard_cost: string }> }>('/mdm/products?limit=200'),
  });
  const products = productsRaw?.items || [];

  const createBill = useMutation({
    mutationFn: () =>
      apiFetch<{ doc_no: string }>('/purchasing/bills', {
        method: 'POST',
        body: JSON.stringify({
          supplier_id: supplierId || suppliers[0]?.id,
          purchase_order_id: poId || null,
          grn_id: grnId || null,
          bill_date: billDate,
          currency: 'USD',
          fx_rate_to_base: '1.00000000',
          lines: lines.map((l) => ({
            product_id: l.product_id || null,
            description: l.description,
            qty: l.qty,
            unit_cost_txn: l.unit_cost_txn,
            tax_rate_pct: l.tax_rate_pct,
          })),
        }),
      }),
    onSuccess: (res) => {
      setErr('');
      setMsg(`Supplier Bill ${res.doc_no} created.`);
      setShowCreate(false);
      qc.invalidateQueries({ queryKey: ['ap-bills-list'] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const billAction = useMutation({
    mutationFn: ({ id, action }: { id: string; action: 'post' | 'override-match' }) =>
      apiFetch(`/purchasing/bills/${id}/${action}`, { method: 'POST', body: JSON.stringify({}) }),
    onSuccess: (_r, vars) => {
      setErr('');
      setMsg(`Supplier bill ${vars.action} succeeded.`);
      qc.invalidateQueries({ queryKey: ['ap-bills-list'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const columns: ColumnDef<BillRow>[] = [
    { accessorKey: 'doc_no', header: 'Bill No', cell: ({ row }) => <span className="font-mono font-semibold">{row.original.doc_no}</span> },
    { accessorKey: 'bill_date', header: 'Bill Date' },
    {
      id: 'amt',
      header: 'Total (USD)',
      cell: ({ row }) => <span className="tabular">${Number(row.original.total_amount_base ?? row.original.total_amount_txn ?? 0).toFixed(2)}</span>,
    },
    {
      accessorKey: 'match_status',
      header: '3-Way Match',
      cell: ({ row }) => <Badge tone={row.original.match_status === 'MATCHED' ? 'success' : 'warning'}>{row.original.match_status}</Badge>,
    },
    { accessorKey: 'status', header: 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'act',
      header: 'Actions',
      cell: ({ row }) => (
        <div className="flex flex-wrap gap-1.5">
          <Link
            href={`/payables/bills/${row.original.id}`}
            className="inline-flex h-7 items-center gap-1 rounded-md border bg-card px-2 text-xs font-medium hover:bg-accent"
          >
            <ExternalLink className="size-3" />
            Detail
          </Link>
          {row.original.status === 'DRAFT' && (
            <Button size="xs" variant="success" onClick={() => billAction.mutate({ id: row.original.id, action: 'post' })}>
              <CheckCircle2 className="size-3" />
              Post AP
            </Button>
          )}
          {row.original.match_status !== 'MATCHED' && row.original.status === 'DRAFT' && (
            <Button size="xs" variant="outline" onClick={() => billAction.mutate({ id: row.original.id, action: 'override-match' })}>
              <ShieldAlert className="size-3" />
              Override Match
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
          icon={FileSpreadsheet}
          title={isKm ? 'វិក្កយបត្រអ្នកផ្គត់ផ្គង់ (UI-AP-01)' : 'Supplier Bills & 3-Way Match (UI-AP-01)'}
          description="Match supplier invoices against Purchase Orders & Goods Receipts, and post Accounts Payable journals"
          actions={
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={() => refetch()}>
                <RefreshCw className="size-3.5" />
                Refresh
              </Button>
              <Button size="sm" onClick={() => setShowCreate((v) => !v)}>
                <Plus className="size-3.5" />
                New Supplier Bill
              </Button>
            </div>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Record Supplier Bill" size="xl">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createBill.mutate();
            }}
            className="space-y-4"
          >
            {err && <Alert tone="danger">{err}</Alert>}
              <div className="grid gap-3 md:grid-cols-4">
                <div className="space-y-1">
                  <label className="text-xs text-muted-foreground">Supplier *</label>
                  <Select
                    value={supplierId || suppliers[0]?.id || ''}
                    onChange={setSupplierId}
                    options={suppliers.map((s) => ({ value: s.id, label: s.name_en }))}
                  />
                </div>
                <div className="space-y-1">
                  <label className="text-xs text-muted-foreground">Purchase Order (Optional)</label>
                  <Select
                    value={poId}
                    onChange={setPoId}
                    options={[{ value: '', label: '— None —' }, ...pos.map((p) => ({ value: p.id, label: `${p.doc_no} (${p.status})` }))]}
                  />
                </div>
                <div className="space-y-1">
                  <label className="text-xs text-muted-foreground">GRN (Optional)</label>
                  <Select
                    value={grnId}
                    onChange={setGrnId}
                    options={[{ value: '', label: '— None —' }, ...grns.map((g) => ({ value: g.id, label: g.doc_no }))]}
                  />
                </div>
                <div className="space-y-1">
                  <label className="text-xs text-muted-foreground">Bill Date *</label>
                  <Input type="date" required value={billDate} onChange={(e) => setBillDate(e.target.value)} />
                </div>
              </div>

              <div className="space-y-2 rounded-lg border p-3">
                <div className="flex justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Bill Lines</span>
                  <Button
                    type="button"
                    size="xs"
                    variant="outline"
                    onClick={() => setLines((prev) => [...prev, { product_id: '', description: '', qty: '1', unit_cost_txn: '100', tax_rate_pct: '10' }])}
                  >
                    <Plus className="size-3" />
                    Add Line
                  </Button>
                </div>
                {lines.map((ln, idx) => (
                  <div key={idx} className="grid gap-2 md:grid-cols-12 items-end">
                    <div className="md:col-span-3">
                      <label className="text-[11px] text-muted-foreground">Product (Optional)</label>
                      <Select
                        value={ln.product_id}
                        onChange={(v) => setLines((prev) => prev.map((r, i) => (i === idx ? { ...r, product_id: v } : r)))}
                        options={[{ value: '', label: '— Expense / Service —' }, ...products.map((p) => ({ value: p.id, label: `${p.sku} — ${p.name_en}` }))]}
                      />
                    </div>
                    <div className="md:col-span-3">
                      <label className="text-[11px] text-muted-foreground">Description</label>
                      <Input value={ln.description} onChange={(e) => setLines((prev) => prev.map((r, i) => (i === idx ? { ...r, description: e.target.value } : r)))} />
                    </div>
                    <div className="md:col-span-2">
                      <label className="text-[11px] text-muted-foreground">Qty</label>
                      <Input type="number" step="any" value={ln.qty} onChange={(e) => setLines((prev) => prev.map((r, i) => (i === idx ? { ...r, qty: e.target.value } : r)))} />
                    </div>
                    <div className="md:col-span-2">
                      <label className="text-[11px] text-muted-foreground">Unit Cost</label>
                      <Input type="number" step="any" value={ln.unit_cost_txn} onChange={(e) => setLines((prev) => prev.map((r, i) => (i === idx ? { ...r, unit_cost_txn: e.target.value } : r)))} />
                    </div>
                    <div className="md:col-span-1">
                      <label className="text-[11px] text-muted-foreground">VAT %</label>
                      <Input type="number" step="any" value={ln.tax_rate_pct} onChange={(e) => setLines((prev) => prev.map((r, i) => (i === idx ? { ...r, tax_rate_pct: e.target.value } : r)))} />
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
                <Button type="submit" disabled={createBill.isPending}>
                  Save Supplier Bill
                </Button>
              </div>
            </form>
        </Modal>

        {isLoading ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">Loading supplier bills...</Card>
        ) : (
          <DataTable columns={columns} data={bills} />
        )}
      </div>
    </ErpShell>
  );
}
