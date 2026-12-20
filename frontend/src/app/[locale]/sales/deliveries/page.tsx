'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { CheckCircle2, ExternalLink, FileText, Plus, RefreshCw, Truck } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, Input, Modal, PageHeader, Select, StatusBadge } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch, getStoredToken } from '@/lib/api';

interface DoRow {
  id: string;
  doc_no: string;
  delivery_date: string;
  total_cogs_base?: string;
  status: string;
}

interface SoOption {
  id: string;
  doc_no: string;
  status: string;
}

export default function SalesDeliveriesPage() {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [soId, setSoId] = useState('');
  const [deliveryDate, setDeliveryDate] = useState(new Date().toISOString().slice(0, 10));
  const [doModalOpen, setDoModalOpen] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: rawDos, isLoading, refetch } = useQuery({
    queryKey: ['sales-deliveries-list'],
    queryFn: () => apiFetch<DoRow[] | { items: DoRow[] }>('/sales/delivery-orders'),
  });
  const dos: DoRow[] = Array.isArray(rawDos) ? rawDos : rawDos?.items || [];

  const { data: orders = [] } = useQuery({
    queryKey: ['sales-orders-confirmed'],
    queryFn: () => apiFetch<SoOption[]>('/sales/orders'),
  });
  const eligibleSos = orders.filter((o) => o.status === 'CONFIRMED' || o.status === 'PARTIALLY_DELIVERED');

  const createDo = useMutation({
    mutationFn: () =>
      apiFetch<{ id: string; doc_no: string }>('/sales/deliveries', {
        method: 'POST',
        body: JSON.stringify({
          sales_order_id: soId || eligibleSos[0]?.id,
          delivery_date: deliveryDate,
        }),
      }),
    onSuccess: (res) => {
      setErr('');
      setMsg(`Delivery Order ${res.doc_no} created from Sales Order.`);
      qc.invalidateQueries({ queryKey: ['sales-deliveries-list'] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const postDo = useMutation({
    mutationFn: (id: string) => apiFetch(`/sales/deliveries/${id}/post`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      setMsg('Delivery posted: FIFO/WAC stock deducted & COGS journal recorded.');
      qc.invalidateQueries({ queryKey: ['sales-deliveries-list'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const openPdf = async (id: string) => {
    const token = getStoredToken();
    const res = await fetch(`/api/v1/documents/delivery-note/${id}/pdf`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    const blob = await res.blob();
    window.open(URL.createObjectURL(blob), '_blank', 'noopener');
  };

  const columns: ColumnDef<DoRow>[] = [
    { accessorKey: 'doc_no', header: 'DO No', cell: ({ row }) => <span className="font-mono font-semibold">{row.original.doc_no}</span> },
    { accessorKey: 'delivery_date', header: isKm ? 'កាលបរិច្ឆេទ' : 'Delivery Date' },
    {
      accessorKey: 'total_cogs_base',
      header: 'COGS (USD)',
      cell: ({ row }) => <span className="tabular">${Number(row.original.total_cogs_base || 0).toFixed(2)}</span>,
    },
    { accessorKey: 'status', header: 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'act',
      header: 'Actions',
      cell: ({ row }) => (
        <div className="flex gap-1.5">
          <Link
            href={`/sales/deliveries/${row.original.id}`}
            className="inline-flex h-7 items-center gap-1 rounded-md border bg-card px-2 text-xs font-medium hover:bg-accent"
          >
            <ExternalLink className="size-3" />
            Detail
          </Link>
          {row.original.status === 'DRAFT' && (
            <Button size="xs" variant="success" onClick={() => postDo.mutate(row.original.id)}>
              <CheckCircle2 className="size-3" />
              Post Issue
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
          icon={Truck}
          title={isKm ? 'បញ្ជាដឹកជញ្ជូនទំនិញ (UI-SAL-03)' : 'Sales Delivery Orders (UI-SAL-03)'}
          description="Dispatch goods from Confirmed Sales Orders, deduct FIFO/WAC inventory, and post COGS journal"
          actions={
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" onClick={() => refetch()}>
                <RefreshCw className="size-3.5" />
                Refresh
              </Button>
              <Button size="sm" onClick={() => setDoModalOpen(true)}>
                <Plus className="size-3.5" />
                New Delivery Order
              </Button>
            </div>
          }
        />
        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Modal
          open={doModalOpen}
          onClose={() => setDoModalOpen(false)}
          title="Generate Delivery Order from Confirmed Sales Order"
          size="md"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createDo.mutate(undefined, { onSuccess: () => setDoModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">Confirmed Sales Order *</label>
              <Select
                value={soId || eligibleSos[0]?.id || ''}
                onChange={setSoId}
                options={
                  eligibleSos.length
                    ? eligibleSos.map((o) => ({ value: o.id, label: `${o.doc_no} (${o.status})` }))
                    : [{ value: '', label: 'No CONFIRMED Sales Orders' }]
                }
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">Delivery Date *</label>
              <Input type="date" required value={deliveryDate} onChange={(e) => setDeliveryDate(e.target.value)} />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setDoModalOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={createDo.isPending || eligibleSos.length === 0}>
                <Plus className="size-3.5" />
                Create Delivery Order
              </Button>
            </div>
          </form>
        </Modal>

        {isLoading ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">Loading deliveries...</Card>
        ) : (
          <DataTable columns={columns} data={dos} />
        )}
      </div>
    </ErpShell>
  );
}
