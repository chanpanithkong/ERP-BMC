'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { ExternalLink, FileCheck2, FilePlus2, FileText, Plus, RefreshCw, Trash2 } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useMemo, useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, Input, Modal, PageHeader, Select, StatusBadge } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch, getStoredToken } from '@/lib/api';

export type CommercialMode = 'quotation' | 'sales_order' | 'sales_invoice' | 'purchase_order';

interface LineDraft {
  product_id: string;
  qty: string;
  unit_price_txn: string;
  discount_pct: string;
  tax_rate_pct: string;
}

interface PartnerRow {
  id: string;
  name_en: string;
  name_km?: string;
}

interface ProductRow {
  id: string;
  sku: string;
  name_en: string;
  sales_price: string;
  standard_cost: string;
}

interface DocRow {
  id: string;
  doc_no: string;
  currency?: string;
  total_txn?: string;
  total_amount_txn?: string;
  balance_due_txn?: string;
  status: string;
  quote_date?: string;
  order_date?: string;
  invoice_date?: string;
}

const MODE_META: Record<
  CommercialMode,
  {
    id: string;
    titleEn: string;
    titleKm: string;
    route: string;
    endpoint: string;
    pdfTpl: string;
    isPurchasing?: boolean;
  }
> = {
  quotation: {
    id: 'UI-SAL-01',
    titleEn: 'Sales Quotations',
    titleKm: 'សម្រង់តម្លៃលក់ (Quotations)',
    route: '/sales/quotations',
    endpoint: '/sales/quotations',
    pdfTpl: 'quotation',
  },
  sales_order: {
    id: 'UI-SAL-02',
    titleEn: 'Sales Orders',
    titleKm: 'បញ្ជាលក់ (Sales Orders)',
    route: '/sales/orders',
    endpoint: '/sales/orders',
    pdfTpl: 'sales-order',
  },
  sales_invoice: {
    id: 'UI-SAL-04',
    titleEn: 'Sales Tax Invoices',
    titleKm: 'វិក្កយបត្រអាករលក់ (Invoices)',
    route: '/sales/invoices',
    endpoint: '/sales/invoices',
    pdfTpl: 'tax-invoice',
  },
  purchase_order: {
    id: 'UI-PUR-04',
    titleEn: 'Purchase Orders',
    titleKm: 'បញ្ជាទិញ (Purchase Orders)',
    route: '/purchasing/orders',
    endpoint: '/purchasing/orders',
    pdfTpl: 'purchase-order',
    isPurchasing: true,
  },
};

export function CommercialDocumentWorkspace({
  mode,
  initialCreateOpen = false,
}: {
  mode: CommercialMode;
  initialCreateOpen?: boolean;
}) {
  const locale = useLocale();
  const isKm = locale === 'km';
  const qc = useQueryClient();
  const meta = MODE_META[mode];

  const today = new Date().toISOString().slice(0, 10);
  const nextMonth = new Date(Date.now() + 30 * 86400_000).toISOString().slice(0, 10);

  const [showCreate, setShowCreate] = useState(initialCreateOpen);
  const [partnerId, setPartnerId] = useState('');
  const [warehouseId, setWarehouseId] = useState('');
  const [salesOrderId, setSalesOrderId] = useState('');
  const [docDate, setDocDate] = useState(today);
  const [dueDate, setDueDate] = useState(nextMonth);
  const [currency, setCurrency] = useState('USD');
  const [fxRate, setFxRate] = useState('1.00000000');
  const [lines, setLines] = useState<LineDraft[]>([
    { product_id: '', qty: '1', unit_price_txn: '100.00', discount_pct: '0', tax_rate_pct: '10' },
  ]);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: docs = [], isLoading, refetch } = useQuery({
    queryKey: ['comm-docs', meta.endpoint],
    queryFn: () => apiFetch<DocRow[]>(meta.endpoint),
  });

  const { data: customersRaw } = useQuery({
    queryKey: ['comm-customers'],
    queryFn: () => apiFetch<{ items: PartnerRow[] } | PartnerRow[]>('/crm/customers?limit=200'),
    enabled: !meta.isPurchasing,
  });

  const { data: suppliers = [] } = useQuery({
    queryKey: ['comm-suppliers'],
    queryFn: () => apiFetch<PartnerRow[]>('/purchasing/suppliers'),
    enabled: Boolean(meta.isPurchasing),
  });

  const { data: warehouses = [] } = useQuery({
    queryKey: ['comm-warehouses'],
    queryFn: () => apiFetch<Array<{ id: string; name_en: string; code: string }>>('/wms/warehouses'),
  });

  const { data: productsRaw } = useQuery({
    queryKey: ['comm-products'],
    queryFn: () => apiFetch<{ items: ProductRow[] } | ProductRow[]>('/mdm/products?limit=200'),
  });

  const { data: salesOrders = [] } = useQuery({
    queryKey: ['comm-so-ref'],
    queryFn: () => apiFetch<DocRow[]>('/sales/orders'),
    enabled: mode === 'sales_invoice',
  });

  const partners: PartnerRow[] = meta.isPurchasing
    ? suppliers
    : Array.isArray(customersRaw)
      ? customersRaw
      : customersRaw?.items || [];

  const products: ProductRow[] = Array.isArray(productsRaw) ? productsRaw : productsRaw?.items || [];

  const totals = useMemo(() => {
    let sub = 0;
    let tax = 0;
    for (const ln of lines) {
      const q = Number(ln.qty || 0);
      const p = Number(ln.unit_price_txn || 0);
      const d = 1 - Number(ln.discount_pct || 0) / 100;
      const t = Number(ln.tax_rate_pct || 0) / 100;
      const net = q * p * d;
      sub += net;
      tax += net * t;
    }
    return { sub, tax, grand: sub + tax };
  }, [lines]);

  const createMutation = useMutation({
    mutationFn: () => {
      const pid = partnerId || partners[0]?.id;
      const wid = warehouseId || warehouses[0]?.id;
      const preparedLines = lines.map((ln) => {
        const prodId = ln.product_id || products[0]?.id;
        return meta.isPurchasing
          ? {
              product_id: prodId,
              qty: ln.qty,
              unit_cost_txn: ln.unit_price_txn,
              tax_rate_pct: ln.tax_rate_pct,
            }
          : {
              product_id: prodId,
              qty: ln.qty,
              unit_price_txn: ln.unit_price_txn,
              discount_pct: ln.discount_pct,
              tax_rate_pct: ln.tax_rate_pct,
            };
      });

      if (mode === 'quotation') {
        return apiFetch<Record<string, unknown>>('/sales/quotations', {
          method: 'POST',
          body: JSON.stringify({
            customer_id: pid,
            quote_date: docDate,
            valid_until: dueDate,
            currency,
            fx_rate_to_base: fxRate,
            lines: preparedLines,
          }),
        });
      }
      if (mode === 'sales_order') {
        return apiFetch<Record<string, unknown>>('/sales/orders', {
          method: 'POST',
          body: JSON.stringify({
            customer_id: pid,
            warehouse_id: wid,
            order_date: docDate,
            currency,
            fx_rate_to_base: fxRate,
            lines: preparedLines,
          }),
        });
      }
      if (mode === 'sales_invoice') {
        return apiFetch<Record<string, unknown>>('/sales/invoices', {
          method: 'POST',
          body: JSON.stringify({
            customer_id: pid,
            sales_order_id: salesOrderId || null,
            invoice_date: docDate,
            due_date: dueDate,
            currency,
            fx_rate_to_base: fxRate,
            lines: salesOrderId ? null : preparedLines,
          }),
        });
      }
      return apiFetch<Record<string, unknown>>('/purchasing/orders', {
        method: 'POST',
        body: JSON.stringify({
          supplier_id: pid,
          warehouse_id: wid,
          order_date: docDate,
          currency,
          fx_rate_to_base: fxRate,
          lines: preparedLines,
        }),
      });
    },
    onSuccess: (res: Record<string, unknown>) => {
      setErr('');
      setMsg(`${meta.titleEn} ${String(res.doc_no || '')} created.`);
      setShowCreate(false);
      qc.invalidateQueries({ queryKey: ['comm-docs', meta.endpoint] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const runAction = useMutation({
    mutationFn: ({ id, path }: { id: string; path: string }) =>
      apiFetch<Record<string, unknown>>(path, { method: 'POST', body: JSON.stringify({}) }),
    onSuccess: (res, vars) => {
      setErr('');
      setMsg(
        res.verification_url
          ? `CamInvoice submitted (${String(res.status)}): ${String(res.verification_url)}`
          : `Action completed${res.status ? ` (${String(res.status)})` : ''}.`
      );
      qc.invalidateQueries({ queryKey: ['comm-docs', meta.endpoint] });
      void vars;
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const openPdf = async (id: string) => {
    const token = getStoredToken();
    const res = await fetch(`/api/v1/documents/${meta.pdfTpl}/${id}/pdf`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    const blob = await res.blob();
    window.open(URL.createObjectURL(blob), '_blank', 'noopener');
  };

  const updateLine = (idx: number, patch: Partial<LineDraft>) => {
    setLines((prev) => prev.map((ln, i) => (i === idx ? { ...ln, ...patch } : ln)));
  };

  const onSelectProduct = (idx: number, prodId: string) => {
    const hit = products.find((p) => p.id === prodId);
    const defaultPrice = hit ? (meta.isPurchasing ? hit.standard_cost : hit.sales_price) : undefined;
    updateLine(idx, {
      product_id: prodId,
      ...(defaultPrice ? { unit_price_txn: defaultPrice } : {}),
    });
  };

  const columns: ColumnDef<DocRow>[] = [
    {
      accessorKey: 'doc_no',
      header: isKm ? 'លេខឯកសារ' : 'Doc No',
      cell: ({ row }) => <span className="font-mono font-semibold">{row.original.doc_no}</span>,
    },
    {
      id: 'date',
      header: isKm ? 'កាលបរិច្ឆេទ' : 'Date',
      cell: ({ row }) => row.original.quote_date || row.original.order_date || row.original.invoice_date || '—',
    },
    { accessorKey: 'currency', header: isKm ? 'រូបិយប័ណ្ណ' : 'Currency' },
    {
      id: 'total',
      header: isKm ? 'ទឹកប្រាក់សរុប' : 'Total',
      cell: ({ row }) => (
        <span className="font-medium tabular">
          ${Number(row.original.total_txn ?? row.original.total_amount_txn ?? 0).toFixed(2)}
        </span>
      ),
    },
    {
      accessorKey: 'status',
      header: isKm ? 'ស្ថានភាព' : 'Status',
      cell: ({ row }) => <StatusBadge status={row.original.status} />,
    },
    {
      id: 'actions',
      header: isKm ? 'សកម្មភាព' : 'Actions',
      cell: ({ row }) => {
        const d = row.original;
        return (
          <div className="flex flex-wrap items-center gap-1.5">
            <Link
              href={`${meta.route}/${d.id}`}
              className="inline-flex h-7 items-center gap-1 rounded-md border bg-card px-2 text-xs font-medium hover:bg-accent"
            >
              <ExternalLink className="size-3" />
              {isKm ? 'លម្អិត' : 'Detail'}
            </Link>
            {mode === 'quotation' && d.status !== 'CONVERTED' && (
              <Button size="xs" onClick={() => runAction.mutate({ id: d.id, path: `/sales/quotations/${d.id}/convert` })}>
                Convert SO
              </Button>
            )}
            {mode === 'sales_order' && d.status === 'DRAFT' && (
              <Button size="xs" variant="success" onClick={() => runAction.mutate({ id: d.id, path: `/sales/orders/${d.id}/confirm` })}>
                Confirm
              </Button>
            )}
            {mode === 'sales_invoice' && d.status === 'DRAFT' && (
              <Button size="xs" variant="success" onClick={() => runAction.mutate({ id: d.id, path: `/sales/invoices/${d.id}/post` })}>
                Post GL
              </Button>
            )}
            {mode === 'sales_invoice' && d.status !== 'DRAFT' && (
              <Button
                size="xs"
                variant="outline"
                onClick={() => runAction.mutate({ id: d.id, path: `/sales/invoices/${d.id}/caminvoice-submit` })}
              >
                <FileCheck2 className="size-3" />
                CamInvoice
              </Button>
            )}
            {mode === 'purchase_order' && d.status === 'DRAFT' && (
              <Button size="xs" variant="success" onClick={() => runAction.mutate({ id: d.id, path: `/purchasing/orders/${d.id}/approve` })}>
                Approve
              </Button>
            )}
            <Button size="xs" variant="outline" onClick={() => openPdf(d.id)}>
              <FileText className="size-3" />
              PDF
            </Button>
          </div>
        );
      },
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          title={isKm ? meta.titleKm : `${meta.titleEn} (${meta.id})`}
          description={`${meta.id} • Multi-line document entry, workflow actions, and Appendix K PDF printing`}
          actions={
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" onClick={() => refetch()}>
                <RefreshCw className="size-3.5" />
                {isKm ? 'ផ្ទុកឡើងវិញ' : 'Refresh'}
              </Button>
              <Button size="sm" onClick={() => setShowCreate((v) => !v)}>
                <FilePlus2 className="size-3.5" />
                {isKm ? 'បង្កើតឯកសារថ្មី' : `New ${meta.titleEn.replace(/s$/, '')}`}
              </Button>
            </div>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Modal
          open={showCreate}
          onClose={() => setShowCreate(false)}
          title={isKm ? 'បង្កើតឯកសារពាណិជ្ជកម្មពហុបន្ទាត់' : `Create ${meta.titleEn.replace(/s$/, '')} (Multi-Line)`}
          size="xl"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createMutation.mutate();
            }}
            className="space-y-4"
          >
            {err && <Alert tone="danger">{err}</Alert>}
              <div className="grid gap-3 md:grid-cols-4">
                <div className="space-y-1 md:col-span-2">
                  <label className="text-xs font-medium text-muted-foreground">
                    {meta.isPurchasing ? (isKm ? 'អ្នកផ្គត់ផ្គង់' : 'Supplier *') : isKm ? 'អតិថិជន' : 'Customer *'}
                  </label>
                  <Select
                    value={partnerId || partners[0]?.id || ''}
                    onChange={setPartnerId}
                    options={partners.map((p) => ({ value: p.id, label: p.name_en }))}
                  />
                </div>
                {(mode === 'sales_order' || mode === 'purchase_order') && (
                  <div className="space-y-1">
                    <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ឃ្លាំង' : 'Warehouse *'}</label>
                    <Select
                      value={warehouseId || warehouses[0]?.id || ''}
                      onChange={setWarehouseId}
                      options={warehouses.map((w) => ({ value: w.id, label: `${w.code} — ${w.name_en}` }))}
                    />
                  </div>
                )}
                {mode === 'sales_invoice' && (
                  <div className="space-y-1">
                    <label className="text-xs font-medium text-muted-foreground">Link Confirmed Sales Order (Optional)</label>
                    <Select
                      value={salesOrderId}
                      onChange={setSalesOrderId}
                      options={[
                        { value: '', label: '— Direct Invoice Lines —' },
                        ...salesOrders.map((so) => ({ value: so.id, label: `${so.doc_no} (${so.status})` })),
                      ]}
                    />
                  </div>
                )}
                <div className="space-y-1">
                  <label className="text-xs font-medium text-muted-foreground">{isKm ? 'កាលបរិច្ឆេទ' : 'Document Date *'}</label>
                  <Input type="date" required value={docDate} onChange={(e) => setDocDate(e.target.value)} />
                </div>
                {(mode === 'quotation' || mode === 'sales_invoice') && (
                  <div className="space-y-1">
                    <label className="text-xs font-medium text-muted-foreground">
                      {mode === 'quotation' ? 'Valid Until *' : 'Due Date'}
                    </label>
                    <Input type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} />
                  </div>
                )}
                <div className="space-y-1">
                  <label className="text-xs font-medium text-muted-foreground">Currency</label>
                  <Select
                    value={currency}
                    onChange={(v) => {
                      setCurrency(v);
                      setFxRate(v === 'KHR' ? '0.00024691' : '1.00000000');
                    }}
                    searchable={false}
                    options={[
                      { value: 'USD', label: 'USD' },
                      { value: 'KHR', label: 'KHR' },
                    ]}
                  />
                </div>
                <div className="space-y-1">
                  <label className="text-xs font-medium text-muted-foreground">FX Rate to Base</label>
                  <Input type="number" step="any" value={fxRate} onChange={(e) => setFxRate(e.target.value)} />
                </div>
              </div>

              {!salesOrderId && (
                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                      {isKm ? 'បន្ទាត់ទំនិញ' : 'Line Items'}
                    </span>
                    <Button
                      type="button"
                      size="xs"
                      variant="outline"
                      onClick={() =>
                        setLines((prev) => [
                          ...prev,
                          { product_id: products[0]?.id || '', qty: '1', unit_price_txn: '100.00', discount_pct: '0', tax_rate_pct: '10' },
                        ])
                      }
                    >
                      <Plus className="size-3" />
                      Add Line
                    </Button>
                  </div>
                  <div className="space-y-2 rounded-lg border p-3">
                    {lines.map((ln, idx) => (
                      <div key={idx} className="grid gap-2 md:grid-cols-12 items-end">
                        <div className="md:col-span-5">
                          <label className="text-[11px] text-muted-foreground">Product</label>
                          <Select
                            value={ln.product_id || products[0]?.id || ''}
                            onChange={(val) => onSelectProduct(idx, val)}
                            options={products.map((p) => ({ value: p.id, label: `${p.sku} — ${p.name_en}` }))}
                          />
                        </div>
                        <div className="md:col-span-2">
                          <label className="text-[11px] text-muted-foreground">Qty</label>
                          <Input type="number" step="any" min="0.0001" value={ln.qty} onChange={(e) => updateLine(idx, { qty: e.target.value })} />
                        </div>
                        <div className="md:col-span-2">
                          <label className="text-[11px] text-muted-foreground">{meta.isPurchasing ? 'Unit Cost' : 'Unit Price'}</label>
                          <Input type="number" step="any" value={ln.unit_price_txn} onChange={(e) => updateLine(idx, { unit_price_txn: e.target.value })} />
                        </div>
                        <div className="md:col-span-2">
                          <label className="text-[11px] text-muted-foreground">VAT %</label>
                          <Input type="number" step="any" value={ln.tax_rate_pct} onChange={(e) => updateLine(idx, { tax_rate_pct: e.target.value })} />
                        </div>
                        <div className="md:col-span-1 flex justify-end">
                          <Button
                            type="button"
                            size="xs"
                            variant="destructive"
                            disabled={lines.length <= 1}
                            onClick={() => setLines((prev) => prev.filter((_, i) => i !== idx))}
                          >
                            <Trash2 className="size-3" />
                          </Button>
                        </div>
                      </div>
                    ))}
                  </div>
                  <div className="flex flex-wrap justify-end gap-6 text-sm tabular">
                    <span>Subtotal: ${totals.sub.toFixed(2)}</span>
                    <span>VAT: ${totals.tax.toFixed(2)}</span>
                    <span className="font-semibold">Total ({currency}): ${totals.grand.toFixed(2)}</span>
                  </div>
                </div>
              )}

              <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
                <Button type="button" variant="outline" onClick={() => setShowCreate(false)}>
                  {isKm ? 'បោះបង់' : 'Cancel'}
                </Button>
                <Button type="submit" disabled={createMutation.isPending}>
                  {createMutation.isPending ? 'Saving...' : isKm ? 'រក្សាទុកឯកសារ' : 'Save Draft Document'}
                </Button>
              </div>
            </form>
        </Modal>

        {isLoading ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">Loading documents...</Card>
        ) : (
          <DataTable columns={columns} data={docs} />
        )}
      </div>
    </ErpShell>
  );
}
