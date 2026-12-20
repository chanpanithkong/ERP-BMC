'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Cpu, ExternalLink, Plus, RefreshCw, Trash2 } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, Input, Modal, PageHeader, Select } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch } from '@/lib/api';

interface BomRow {
  id: string;
  bom_code: string;
  product_id: string;
  output_qty: string;
  lines_count?: number;
}

interface BomLineDraft {
  component_product_id: string;
  qty_required: string;
  scrap_pct: string;
}

export default function ManufacturingBomsPage() {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [bomCode, setBomCode] = useState('');
  const [productId, setProductId] = useState('');
  const [outputQty, setOutputQty] = useState('1.000000');
  const [lines, setLines] = useState<BomLineDraft[]>([{ component_product_id: '', qty_required: '2', scrap_pct: '0' }]);
  const [bomModalOpen, setBomModalOpen] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: boms = [], isLoading, refetch } = useQuery({
    queryKey: ['mfg-boms-list'],
    queryFn: () => apiFetch<BomRow[]>('/mfg/boms'),
  });

  const { data: productsRaw } = useQuery({
    queryKey: ['mdm-products-bom'],
    queryFn: () => apiFetch<{ items: Array<{ id: string; sku: string; name_en: string }> }>('/mdm/products?limit=200'),
  });
  const products = productsRaw?.items || [];

  const createBom = useMutation({
    mutationFn: () =>
      apiFetch<{ bom_code: string }>('/mfg/boms', {
        method: 'POST',
        body: JSON.stringify({
          bom_code: bomCode,
          product_id: productId || products[0]?.id,
          output_qty: outputQty,
          lines: lines.map((l) => ({
            component_product_id: l.component_product_id || products[1]?.id || products[0]?.id,
            qty_required: l.qty_required,
            scrap_pct: l.scrap_pct,
          })),
        }),
      }),
    onSuccess: (res) => {
      setErr('');
      setMsg(`BOM ${res.bom_code} saved.`);
      setBomCode('');
      qc.invalidateQueries({ queryKey: ['mfg-boms-list'] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const columns: ColumnDef<BomRow>[] = [
    { accessorKey: 'bom_code', header: 'BOM Code', cell: ({ row }) => <span className="font-mono font-semibold">{row.original.bom_code}</span> },
    { accessorKey: 'product_id', header: 'Finished Product ID', cell: ({ row }) => <span className="font-mono text-xs">{row.original.product_id}</span> },
    { accessorKey: 'output_qty', header: 'Output Qty' },
    {
      id: 'act',
      header: 'Detail',
      cell: ({ row }) => (
        <Link
          href={`/manufacturing/boms/${row.original.id}`}
          className="inline-flex h-7 items-center gap-1 rounded-md border bg-card px-2 text-xs font-medium hover:bg-accent"
        >
          <ExternalLink className="size-3" />
          Detail
        </Link>
      ),
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={Cpu}
          title={isKm ? 'រចនាសម្ព័ន្ធផលិតកម្ម BOM (UI-MFG-01)' : 'Bills of Materials (UI-MFG-01)'}
          description="Define multi-component production recipes with scrap factors for Work Orders & MRP explosion"
          actions={
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" onClick={() => refetch()}>
                <RefreshCw className="size-3.5" />
                Refresh
              </Button>
              <Button size="sm" onClick={() => setBomModalOpen(true)}>
                <Plus className="size-3.5" />
                New BOM
              </Button>
            </div>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Modal open={bomModalOpen} onClose={() => setBomModalOpen(false)} title="Build Multi-Line BOM" size="xl">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createBom.mutate(undefined, { onSuccess: () => setBomModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="grid gap-3 md:grid-cols-3">
              <div className="space-y-1">
                <label className="text-xs text-muted-foreground">BOM Code *</label>
                <Input required value={bomCode} onChange={(e) => setBomCode(e.target.value)} placeholder="BOM-FG-001" />
              </div>
              <div className="space-y-1">
                <label className="text-xs text-muted-foreground">Finished Product *</label>
                <Select
                  value={productId || products[0]?.id || ''}
                  onChange={setProductId}
                  options={products.map((p) => ({ value: p.id, label: `${p.sku} — ${p.name_en}` }))}
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs text-muted-foreground">Output Quantity *</label>
                <Input required type="number" step="any" value={outputQty} onChange={(e) => setOutputQty(e.target.value)} />
              </div>
            </div>

            <div className="space-y-2 rounded-lg border p-3">
              <div className="flex justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Raw Components</span>
                <Button
                  type="button"
                  size="xs"
                  variant="outline"
                  onClick={() => setLines((prev) => [...prev, { component_product_id: '', qty_required: '1', scrap_pct: '0' }])}
                >
                  <Plus className="size-3" />
                  Add Component
                </Button>
              </div>
              {lines.map((ln, idx) => (
                <div key={idx} className="grid gap-2 md:grid-cols-12 items-end">
                  <div className="md:col-span-7">
                    <label className="text-[11px] text-muted-foreground">Component Material</label>
                    <Select
                      value={ln.component_product_id || products[1]?.id || products[0]?.id || ''}
                      onChange={(v) => setLines((prev) => prev.map((r, i) => (i === idx ? { ...r, component_product_id: v } : r)))}
                      options={products.map((p) => ({ value: p.id, label: `${p.sku} — ${p.name_en}` }))}
                    />
                  </div>
                  <div className="md:col-span-2">
                    <label className="text-[11px] text-muted-foreground">Qty Required</label>
                    <Input type="number" step="any" value={ln.qty_required} onChange={(e) => setLines((prev) => prev.map((r, i) => (i === idx ? { ...r, qty_required: e.target.value } : r)))} />
                  </div>
                  <div className="md:col-span-2">
                    <label className="text-[11px] text-muted-foreground">Scrap %</label>
                    <Input type="number" step="any" value={ln.scrap_pct} onChange={(e) => setLines((prev) => prev.map((r, i) => (i === idx ? { ...r, scrap_pct: e.target.value } : r)))} />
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
              <Button type="button" variant="outline" onClick={() => setBomModalOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={createBom.isPending}>
                Save Bill of Materials
              </Button>
            </div>
          </form>
        </Modal>

        {isLoading ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">Loading BOMs...</Card>
        ) : (
          <DataTable columns={columns} data={boms} />
        )}
      </div>
    </ErpShell>
  );
}
