'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { CheckCircle2, ExternalLink, FileText, PackageCheck, Plus, RefreshCw } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useEffect, useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, Input, Modal, PageHeader, Select, StatusBadge } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch, getStoredToken } from '@/lib/api';

interface GrnRow {
  id: string;
  doc_no: string;
  receipt_date: string;
  total_cost_base: string;
  status: string;
}

interface PoOption {
  id: string;
  doc_no: string;
  status: string;
}

interface PoDetail {
  id: string;
  doc_no: string;
  lines: Array<{
    id: string;
    product_id: string;
    qty_ordered: string;
    qty_received: string;
    unit_cost_txn: string;
  }>;
}

interface GrnLineDraft {
  purchase_order_line_id: string;
  product_id: string;
  qty_received: string;
  lot_no: string;
  expiry_date: string;
}

export default function GoodsReceiptsPage() {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [poId, setPoId] = useState('');
  const [receiptDate, setReceiptDate] = useState(new Date().toISOString().slice(0, 10));
  const [grnLines, setGrnLines] = useState<GrnLineDraft[]>([]);
  const [grnModalOpen, setGrnModalOpen] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: rawGrns, isLoading, refetch } = useQuery({
    queryKey: ['pur-grn-list'],
    queryFn: () => apiFetch<GrnRow[] | { items: GrnRow[] }>('/purchasing/goods-receipts'),
  });
  const grns: GrnRow[] = Array.isArray(rawGrns) ? rawGrns : rawGrns?.items || [];

  const { data: pos = [] } = useQuery({
    queryKey: ['pur-orders-approved'],
    queryFn: () => apiFetch<PoOption[]>('/purchasing/orders'),
  });
  const eligiblePos = pos.filter((p) => p.status === 'APPROVED' || p.status === 'PARTIALLY_RECEIVED');
  const activePoId = poId || eligiblePos[0]?.id || '';

  const { data: poDetail } = useQuery({
    queryKey: ['pur-po-detail', activePoId],
    queryFn: () => apiFetch<PoDetail>(`/purchasing/orders/${activePoId}`),
    enabled: Boolean(activePoId),
  });

  useEffect(() => {
    if (!poDetail?.lines) return;
    setGrnLines(
      poDetail.lines
        .filter((l) => Number(l.qty_ordered) > Number(l.qty_received))
        .map((l) => ({
          purchase_order_line_id: l.id,
          product_id: l.product_id,
          qty_received: String(Math.max(0, Number(l.qty_ordered) - Number(l.qty_received))),
          lot_no: '',
          expiry_date: '',
        }))
    );
  }, [poDetail]);

  const createGrn = useMutation({
    mutationFn: () =>
      apiFetch<{ id: string; doc_no: string }>('/purchasing/grn', {
        method: 'POST',
        body: JSON.stringify({
          purchase_order_id: activePoId,
          receipt_date: receiptDate,
          lines: grnLines.map((l) => ({
            purchase_order_line_id: l.purchase_order_line_id,
            qty_received: l.qty_received,
            lot_no: l.lot_no || null,
            expiry_date: l.expiry_date || null,
          })),
        }),
      }),
    onSuccess: (res) => {
      setErr('');
      setMsg(`GRN ${res.doc_no} created.`);
      qc.invalidateQueries({ queryKey: ['pur-grn-list'] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const postGrn = useMutation({
    mutationFn: (id: string) => apiFetch(`/purchasing/grn/${id}/post`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      setMsg('GRN posted: stock received into inventory & GRNI clearing journal posted.');
      qc.invalidateQueries({ queryKey: ['pur-grn-list'] });
      qc.invalidateQueries({ queryKey: ['pur-orders-approved'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const openPdf = async (id: string) => {
    const token = getStoredToken();
    const res = await fetch(`/api/v1/documents/grn/${id}/pdf`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    const blob = await res.blob();
    window.open(URL.createObjectURL(blob), '_blank', 'noopener');
  };

  const columns: ColumnDef<GrnRow>[] = [
    { accessorKey: 'doc_no', header: 'GRN No', cell: ({ row }) => <span className="font-mono font-semibold">{row.original.doc_no}</span> },
    { accessorKey: 'receipt_date', header: isKm ? 'កាលបរិច្ឆេទទទួល' : 'Receipt Date' },
    {
      accessorKey: 'total_cost_base',
      header: 'Cost (USD)',
      cell: ({ row }) => <span className="tabular">${Number(row.original.total_cost_base || 0).toFixed(2)}</span>,
    },
    { accessorKey: 'status', header: 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'act',
      header: 'Actions',
      cell: ({ row }) => (
        <div className="flex gap-1.5">
          <Link
            href={`/purchasing/receipts/${row.original.id}`}
            className="inline-flex h-7 items-center gap-1 rounded-md border bg-card px-2 text-xs font-medium hover:bg-accent"
          >
            <ExternalLink className="size-3" />
            Detail
          </Link>
          {row.original.status === 'DRAFT' && (
            <Button size="xs" variant="success" onClick={() => postGrn.mutate(row.original.id)}>
              <CheckCircle2 className="size-3" />
              Post GRN
            </Button>
          )}
          <Button size="xs" variant="outline" onClick={() => openPdf(row.original.id)}>
            <FileText className="size-3" />
            PDF
          </Button>
        </div>
      ),
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={PackageCheck}
          title={isKm ? 'ការទទួលទំនិញចូលឃ្លាំង GRN (UI-PUR-05)' : 'Goods Receipts / GRN (UI-PUR-05)'}
          description="Receive approved Purchase Orders with Lot/Batch/Expiry capture and post Dr 1310 Inventory / Cr 2120 GRNI"
          actions={
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" onClick={() => refetch()}>
                <RefreshCw className="size-3.5" />
                Refresh
              </Button>
              <Button size="sm" onClick={() => setGrnModalOpen(true)}>
                <Plus className="size-3.5" />
                Receive PO (GRN)
              </Button>
            </div>
          }
        />
        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Modal open={grnModalOpen} onClose={() => setGrnModalOpen(false)} title="Receive Approved Purchase Order into GRN" size="xl">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createGrn.mutate(undefined, { onSuccess: () => setGrnModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="grid gap-3 md:grid-cols-3">
              <div className="space-y-1 md:col-span-2">
                <label className="text-xs text-muted-foreground">Approved Purchase Order *</label>
                <Select
                  value={activePoId}
                  onChange={setPoId}
                  options={
                    eligiblePos.length
                      ? eligiblePos.map((p) => ({ value: p.id, label: `${p.doc_no} (${p.status})` }))
                      : [{ value: '', label: 'No APPROVED Purchase Orders' }]
                  }
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs text-muted-foreground">Receipt Date *</label>
                <Input type="date" required value={receiptDate} onChange={(e) => setReceiptDate(e.target.value)} />
              </div>
            </div>

            {grnLines.length > 0 && (
              <div className="space-y-2 rounded-lg border p-3">
                <div className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">PO Lines to Receive</div>
                {grnLines.map((ln, idx) => (
                  <div key={ln.purchase_order_line_id} className="grid gap-2 md:grid-cols-4 items-end">
                    <div>
                      <label className="text-[11px] text-muted-foreground">PO Line / Product</label>
                      <div className="rounded border bg-muted/30 px-2.5 py-2 font-mono text-xs">{ln.product_id.slice(0, 12)}</div>
                    </div>
                    <div>
                      <label className="text-[11px] text-muted-foreground">Qty Received</label>
                      <Input
                        type="number"
                        step="any"
                        value={ln.qty_received}
                        onChange={(e) => setGrnLines((prev) => prev.map((r, i) => (i === idx ? { ...r, qty_received: e.target.value } : r)))}
                      />
                    </div>
                    <div>
                      <label className="text-[11px] text-muted-foreground">Lot / Batch No</label>
                      <Input
                        value={ln.lot_no}
                        placeholder="LOT-2026-01"
                        onChange={(e) => setGrnLines((prev) => prev.map((r, i) => (i === idx ? { ...r, lot_no: e.target.value } : r)))}
                      />
                    </div>
                    <div>
                      <label className="text-[11px] text-muted-foreground">Expiry Date</label>
                      <Input
                        type="date"
                        value={ln.expiry_date}
                        onChange={(e) => setGrnLines((prev) => prev.map((r, i) => (i === idx ? { ...r, expiry_date: e.target.value } : r)))}
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}

            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setGrnModalOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={createGrn.isPending || grnLines.length === 0}>
                <Plus className="size-3.5" />
                Create Draft GRN
              </Button>
            </div>
          </form>
        </Modal>

        {isLoading ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">Loading GRNs...</Card>
        ) : (
          <DataTable columns={columns} data={grns} />
        )}
      </div>
    </ErpShell>
  );
}
