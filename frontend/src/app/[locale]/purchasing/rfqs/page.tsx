'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Award, ClipboardList, ExternalLink, Plus, RefreshCw, Trash2 } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, Modal, PageHeader, Select, StatusBadge } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch } from '@/lib/api';

interface RfqRow {
  id: string;
  doc_no: string;
  issue_date: string;
  closing_date: string | null;
  status: string;
}

interface RfqRespRow {
  id: string;
  rfq_id: string;
  supplier_id: string;
  quoted_total_base: string;
  lead_time_days: number;
  is_selected: boolean;
}

export default function PurchasingRfqsPage() {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();

  const [issueDate, setIssueDate] = useState(new Date().toISOString().slice(0, 10));
  const [closingDate, setClosingDate] = useState(new Date(Date.now() + 7 * 86400_000).toISOString().slice(0, 10));
  const [rfqLines, setRfqLines] = useState<Array<{ product_id: string; qty_requested: string }>>([
    { product_id: '', qty_requested: '10' },
  ]);

  const [respRfqId, setRespRfqId] = useState('');
  const [respSupplierId, setRespSupplierId] = useState('');
  const [quotedTotal, setQuotedTotal] = useState('500.00');
  const [leadDays, setLeadDays] = useState('5');
  const [awardWhId, setAwardWhId] = useState('');
  const [rfqModalOpen, setRfqModalOpen] = useState(false);
  const [bidModalOpen, setBidModalOpen] = useState(false);

  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: rfqs = [], refetch } = useQuery({
    queryKey: ['pur-rfqs-list'],
    queryFn: () => apiFetch<RfqRow[]>('/purchasing/rfqs'),
  });
  const { data: rawResps } = useQuery({
    queryKey: ['pur-rfq-resps'],
    queryFn: () => apiFetch<RfqRespRow[] | { items: RfqRespRow[] }>('/purchasing/rfq-responses'),
  });
  const responses: RfqRespRow[] = Array.isArray(rawResps) ? rawResps : rawResps?.items || [];

  const { data: productsRaw } = useQuery({
    queryKey: ['rfq-products'],
    queryFn: () => apiFetch<{ items: Array<{ id: string; sku: string; name_en: string }> }>('/mdm/products?limit=200'),
  });
  const products = productsRaw?.items || [];

  const { data: suppliers = [] } = useQuery({
    queryKey: ['rfq-suppliers'],
    queryFn: () => apiFetch<Array<{ id: string; name_en: string }>>('/purchasing/suppliers'),
  });
  const { data: warehouses = [] } = useQuery({
    queryKey: ['rfq-warehouses'],
    queryFn: () => apiFetch<Array<{ id: string; code: string; name_en: string }>>('/wms/warehouses'),
  });

  const createRfq = useMutation({
    mutationFn: () =>
      apiFetch<{ doc_no: string }>('/purchasing/rfqs', {
        method: 'POST',
        body: JSON.stringify({
          issue_date: issueDate,
          closing_date: closingDate || null,
          lines: rfqLines.map((l) => ({
            product_id: l.product_id || products[0]?.id,
            qty_requested: l.qty_requested,
          })),
        }),
      }),
    onSuccess: (res) => {
      setErr('');
      setMsg(`RFQ ${res.doc_no} created.`);
      qc.invalidateQueries({ queryKey: ['pur-rfqs-list'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const addBid = useMutation({
    mutationFn: () => {
      const targetRfq = respRfqId || rfqs[0]?.id;
      return apiFetch(`/purchasing/rfqs/${targetRfq}/responses`, {
        method: 'POST',
        body: JSON.stringify({
          supplier_id: respSupplierId || suppliers[0]?.id,
          quoted_total_base: quotedTotal,
          lead_time_days: Number(leadDays || 7),
        }),
      });
    },
    onSuccess: () => {
      setErr('');
      setMsg('Supplier quotation recorded.');
      qc.invalidateQueries({ queryKey: ['pur-rfq-resps'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const awardBid = useMutation({
    mutationFn: (r: RfqRespRow) =>
      apiFetch<{ po_doc_no: string }>(`/purchasing/rfqs/${r.rfq_id}/award`, {
        method: 'POST',
        body: JSON.stringify({
          response_id: r.id,
          warehouse_id: awardWhId || warehouses[0]?.id,
        }),
      }),
    onSuccess: (res) => {
      setErr('');
      setMsg(`RFQ awarded! Purchase Order ${res.po_doc_no} generated.`);
      qc.invalidateQueries({ queryKey: ['pur-rfqs-list'] });
      qc.invalidateQueries({ queryKey: ['pur-rfq-resps'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const rfqCols: ColumnDef<RfqRow>[] = [
    { accessorKey: 'doc_no', header: 'RFQ No', cell: ({ row }) => <span className="font-mono font-semibold">{row.original.doc_no}</span> },
    { accessorKey: 'issue_date', header: 'Issue Date' },
    { accessorKey: 'closing_date', header: 'Closing Date' },
    { accessorKey: 'status', header: 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'act',
      header: 'Detail',
      cell: ({ row }) => (
        <Link href={`/purchasing/rfqs/${row.original.id}`} className="inline-flex h-7 items-center gap-1 rounded-md border bg-card px-2 text-xs font-medium hover:bg-accent">
          <ExternalLink className="size-3" />
          Detail
        </Link>
      ),
    },
  ];

  const supMap = new Map(suppliers.map((s) => [s.id, s.name_en]));
  const rfqMap = new Map(rfqs.map((r) => [r.id, r.doc_no]));

  const bidCols: ColumnDef<RfqRespRow>[] = [
    { id: 'rfq', header: 'RFQ', cell: ({ row }) => <span className="font-mono font-semibold">{rfqMap.get(row.original.rfq_id) || row.original.rfq_id.slice(0, 8)}</span> },
    { id: 'sup', header: 'Supplier', cell: ({ row }) => supMap.get(row.original.supplier_id) || row.original.supplier_id.slice(0, 8) },
    { accessorKey: 'quoted_total_base', header: 'Quoted Total ($)', cell: ({ row }) => <span className="tabular font-semibold">${Number(row.original.quoted_total_base).toFixed(2)}</span> },
    { accessorKey: 'lead_time_days', header: 'Lead Time (Days)' },
    { accessorKey: 'is_selected', header: 'Awarded', cell: ({ row }) => <Badge tone={row.original.is_selected ? 'success' : 'neutral'}>{row.original.is_selected ? 'AWARDED' : 'PENDING'}</Badge> },
    {
      id: 'act',
      header: 'Action',
      cell: ({ row }) =>
        !row.original.is_selected && (
          <Button size="xs" variant="success" onClick={() => awardBid.mutate(row.original)}>
            <Award className="size-3" />
            Award & Generate PO
          </Button>
        ),
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={ClipboardList}
          title={isKm ? 'សំណើសម្រង់តម្លៃ RFQ និងការប្រៀបធៀបអ្នកផ្គត់ផ្គង់ (UI-PUR-03)' : 'Requests for Quotation & Vendor Matrix (UI-PUR-03)'}
          description="Issue multi-item RFQs, record competing supplier quotes, compare price/lead-time, and award directly to PO"
          actions={
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" onClick={() => refetch()}>
                <RefreshCw className="size-3.5" />
                Refresh
              </Button>
              <Button variant="outline" size="sm" onClick={() => setBidModalOpen(true)} disabled={rfqs.length === 0}>
                <Plus className="size-3.5" />
                Record Vendor Quote
              </Button>
              <Button size="sm" onClick={() => setRfqModalOpen(true)}>
                <Plus className="size-3.5" />
                New RFQ
              </Button>
            </div>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Modal open={rfqModalOpen} onClose={() => setRfqModalOpen(false)} title="Create Request for Quotation (RFQ)" size="lg">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createRfq.mutate(undefined, { onSuccess: () => setRfqModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="grid gap-3 md:grid-cols-2">
              <div className="space-y-1">
                <label className="text-xs text-muted-foreground">Issue Date *</label>
                <Input type="date" required value={issueDate} onChange={(e) => setIssueDate(e.target.value)} />
              </div>
              <div className="space-y-1">
                <label className="text-xs text-muted-foreground">Closing Date</label>
                <Input type="date" value={closingDate} onChange={(e) => setClosingDate(e.target.value)} />
              </div>
            </div>
            <div className="space-y-2 rounded-lg border p-3">
              <div className="flex justify-between">
                <span className="text-xs font-semibold text-muted-foreground">Requested Products</span>
                <Button type="button" size="xs" variant="outline" onClick={() => setRfqLines((p) => [...p, { product_id: '', qty_requested: '5' }])}>
                  <Plus className="size-3" /> Add Item
                </Button>
              </div>
              {rfqLines.map((ln, idx) => (
                <div key={idx} className="grid grid-cols-12 gap-2 items-end">
                  <div className="col-span-7">
                    <Select
                      value={ln.product_id || products[0]?.id || ''}
                      onChange={(v) => setRfqLines((p) => p.map((r, i) => (i === idx ? { ...r, product_id: v } : r)))}
                      options={products.map((p) => ({ value: p.id, label: `${p.sku} — ${p.name_en}` }))}
                    />
                  </div>
                  <div className="col-span-4">
                    <Input type="number" step="any" value={ln.qty_requested} onChange={(e) => setRfqLines((p) => p.map((r, i) => (i === idx ? { ...r, qty_requested: e.target.value } : r)))} />
                  </div>
                  <div className="col-span-1">
                    <Button type="button" size="xs" variant="destructive" disabled={rfqLines.length <= 1} onClick={() => setRfqLines((p) => p.filter((_, i) => i !== idx))}>
                      <Trash2 className="size-3" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setRfqModalOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={createRfq.isPending}>
                Create RFQ
              </Button>
            </div>
          </form>
        </Modal>

        <Modal open={bidModalOpen} onClose={() => setBidModalOpen(false)} title="Record Vendor Bid Response" size="lg">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              addBid.mutate(undefined, { onSuccess: () => setBidModalOpen(false) });
            }}
            className="grid gap-3 md:grid-cols-2"
          >
            <div className="space-y-1">
              <label className="text-xs text-muted-foreground">RFQ *</label>
              <Select value={respRfqId || rfqs[0]?.id || ''} onChange={setRespRfqId} options={rfqs.map((r) => ({ value: r.id, label: `${r.doc_no} (${r.status})` }))} />
            </div>
            <div className="space-y-1">
              <label className="text-xs text-muted-foreground">Supplier *</label>
              <Select value={respSupplierId || suppliers[0]?.id || ''} onChange={setRespSupplierId} options={suppliers.map((s) => ({ value: s.id, label: s.name_en }))} />
            </div>
            <div className="space-y-1">
              <label className="text-xs text-muted-foreground">Quoted Total ($) *</label>
              <Input type="number" step="any" required value={quotedTotal} onChange={(e) => setQuotedTotal(e.target.value)} />
            </div>
            <div className="space-y-1">
              <label className="text-xs text-muted-foreground">Lead Time (Days)</label>
              <Input type="number" value={leadDays} onChange={(e) => setLeadDays(e.target.value)} />
            </div>
            <div className="space-y-1 md:col-span-2">
              <label className="text-xs text-muted-foreground">Award Warehouse</label>
              <Select value={awardWhId || warehouses[0]?.id || ''} onChange={setAwardWhId} options={warehouses.map((w) => ({ value: w.id, label: `${w.code} — ${w.name_en}` }))} />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4 md:col-span-2">
              <Button type="button" variant="outline" onClick={() => setBidModalOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={addBid.isPending || rfqs.length === 0}>
                Record Vendor Quote
              </Button>
            </div>
          </form>
        </Modal>

        <div className="space-y-2">
          <h3 className="text-sm font-semibold">Vendor Quotation Comparison Matrix</h3>
          <DataTable columns={bidCols} data={responses} />
        </div>

        <div className="space-y-2">
          <h3 className="text-sm font-semibold">All RFQs</h3>
          <DataTable columns={rfqCols} data={rfqs} />
        </div>
      </div>
    </ErpShell>
  );
}
