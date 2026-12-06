'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Calculator, CheckCircle2, FileText, Landmark } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, NativeSelect, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { apiFetch, downloadAuthenticatedFile } from '@/lib/api';

interface TaxBox {
  box: string;
  label_en: string;
  label_km: string;
  amount_usd: string;
  amount_khr: string;
}

interface GdtFiling {
  id: string;
  form_code: string;
  gdt_code: string;
  title_en: string;
  title_km: string;
  tax_year: number;
  tax_month: number | null;
  status: string;
  filing_date: string;
  total_tax_due_base: string;
  total_tax_due_khr: string;
  fx_rate_khr: string;
  line_items: { boxes?: TaxBox[]; invoice_count?: number; bill_count?: number; payslip_count?: number };
}

interface TaxLedgerRow {
  id: string;
  tax_type: string;
  source_doc_type: string;
  posting_date: string;
  taxable_base: string;
  tax_amount_base: string;
}

export default function CambodiaTaxPage() {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();

  const [formCode, setFormCode] = useState('P101_VAT');
  const [taxYear, setTaxYear] = useState('2026');
  const [taxMonth, setTaxMonth] = useState('12');
  const [selected, setSelected] = useState<GdtFiling | null>(null);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: filings } = useQuery({
    queryKey: ['kh-tax-filings'],
    queryFn: () => apiFetch<GdtFiling[]>('/accounting/tax-forms'),
  });

  const { data: taxLedger } = useQuery({
    queryKey: ['acc-tax-ledger'],
    queryFn: () => apiFetch<TaxLedgerRow[]>('/accounting/tax-ledger'),
  });

  const computeMutation = useMutation({
    mutationFn: () =>
      apiFetch<GdtFiling>('/accounting/tax-forms/compute', {
        method: 'POST',
        body: JSON.stringify({
          form_code: formCode,
          tax_year: Number(taxYear),
          tax_month: formCode === 'TOI_ANNUAL' ? null : Number(taxMonth),
          fx_rate_khr: 4050,
        }),
      }),
    onSuccess: (res) => {
      setErr('');
      setSelected(res);
      setMsg(isKm ? `បានគណនាទម្រង់ពន្ធ GDT ${res.gdt_code} ដោយជោគជ័យ` : `Computed GDT ${res.gdt_code} declaration from live ledger & payroll data.`);
      qc.invalidateQueries({ queryKey: ['kh-tax-filings'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const submitFiling = useMutation({
    mutationFn: (id: string) => apiFetch<GdtFiling>(`/accounting/tax-forms/${id}/submit`, { method: 'POST' }),
    onSuccess: (res) => {
      setSelected(res);
      setMsg(isKm ? 'បានដាក់ស្នើប្រកាសពន្ធ GDT' : `Submitted ${res.gdt_code} to GDT e-Filing register.`);
      qc.invalidateQueries({ queryKey: ['kh-tax-filings'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const markPaid = useMutation({
    mutationFn: (id: string) => apiFetch<GdtFiling>(`/accounting/tax-forms/${id}/mark-paid`, { method: 'POST' }),
    onSuccess: (res) => {
      setSelected(res);
      setMsg(isKm ? 'បានកត់ត្រាការបង់ពន្ធរួចរាល់' : `Marked ${res.gdt_code} return as PAID.`);
      qc.invalidateQueries({ queryKey: ['kh-tax-filings'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const activeFiling = selected || filings?.[0] || null;

  const filingCols: ColumnDef<GdtFiling>[] = [
    { accessorKey: 'gdt_code', header: isKm ? 'ទម្រង់ GDT' : 'Form', cell: ({ row }) => <Badge tone="primary">{row.original.gdt_code}</Badge> },
    {
      id: 'period',
      header: isKm ? 'ការិយបរិច្ឆេទ' : 'Tax Period',
      cell: ({ row }) => (
        <span className="font-mono">
          {row.original.tax_month ? `${row.original.tax_year}-${String(row.original.tax_month).padStart(2, '0')}` : `${row.original.tax_year} (Annual)`}
        </span>
      ),
    },
    {
      accessorKey: 'total_tax_due_base',
      header: isKm ? 'ពន្ធត្រូវបង់ ($)' : 'Tax Due (USD)',
      cell: ({ row }) => <span className="font-mono font-semibold">${Number(row.original.total_tax_due_base).toLocaleString()}</span>,
    },
    {
      accessorKey: 'total_tax_due_khr',
      header: isKm ? 'ពន្ធត្រូវបង់ (KHR)' : 'Tax Due (KHR)',
      cell: ({ row }) => <span className="font-mono">{Number(row.original.total_tax_due_khr).toLocaleString()} ៛</span>,
    },
    { accessorKey: 'status', header: isKm ? 'ស្ថានភាព' : 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'actions',
      header: isKm ? 'សកម្មភាព' : 'Actions',
      cell: ({ row }) => (
        <div className="flex flex-wrap gap-1.5">
          <Button size="xs" variant="outline" onClick={() => setSelected(row.original)}>
            {isKm ? 'មើលលម្អិត' : 'Inspect'}
          </Button>
          <Button
            size="xs"
            variant="outline"
            onClick={() => downloadAuthenticatedFile(`/accounting/tax-forms/${row.original.id}/pdf`, `GDT-${row.original.form_code}.pdf`).catch((e) => setErr(e.message))}
          >
            <FileText className="size-3" /> PDF
          </Button>
          {row.original.status === 'DRAFT' && (
            <Button size="xs" onClick={() => submitFiling.mutate(row.original.id)}>
              {isKm ? 'ដាក់ស្នើ' : 'Submit'}
            </Button>
          )}
          {row.original.status === 'SUBMITTED' && (
            <Button size="xs" variant="secondary" onClick={() => markPaid.mutate(row.original.id)}>
              <CheckCircle2 className="size-3" /> {isKm ? 'បានបង់' : 'Mark Paid'}
            </Button>
          )}
        </div>
      ),
    },
  ];

  const ledgerCols: ColumnDef<TaxLedgerRow>[] = [
    { accessorKey: 'posting_date', header: isKm ? 'កាលបរិច្ឆេទ' : 'Date' },
    { accessorKey: 'tax_type', header: isKm ? 'ប្រភេទពន្ធ' : 'Tax Type' },
    { accessorKey: 'source_doc_type', header: isKm ? 'ប្រភពឯកសារ' : 'Source Doc' },
    { accessorKey: 'taxable_base', header: isKm ? 'មូលដ្ឋានជាប់ពន្ធ ($)' : 'Taxable Base ($)' },
    { accessorKey: 'tax_amount_base', header: isKm ? 'ប្រាក់ពន្ធ ($)' : 'Tax Amount ($)' },
  ];

  return (
    <ErpShell>
      <div className="space-y-5">
        <PageHeader
          icon={Landmark}
          title={isKm ? 'ប្រកាសពន្ធអគ្គនាយកដ្ឋានពន្ធដារ (GDT កម្ពុជា)' : 'Cambodia GDT Tax Forms & Statutory Returns'}
          description={isKm ? 'គណនាទម្រង់ P 101 VAT, P 102 ToS/NSSF, WHT, PToI 1% និងពន្ធប្រចាំឆ្នាំ ToI 20% ព្រមទាំងបោះពុម្ព PDF' : 'Generate official Cambodia GDT monthly & annual declarations (P101 VAT, P102 ToS, WHT, PToI 1%, Annual ToI 20%) directly from live GL & Payroll'}
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Card className="p-4 space-y-3">
          <h2 className="text-sm font-semibold khmer-safe">
            {isKm ? 'បង្កើត និងគណនាប្រកាសពន្ធ GDT ថ្មី' : 'Compute Cambodia GDT Declaration'}
          </h2>
          <div className="grid gap-3 sm:grid-cols-4">
            <NativeSelect value={formCode} onChange={(e) => setFormCode(e.target.value)}>
              <option value="P101_VAT">P 101 — Monthly VAT Return (10%)</option>
              <option value="P102_TOS">P 102 — Monthly Tax on Salary (ToS & NSSF)</option>
              <option value="WHT_RETURN">WHT — Withholding Tax Return (Art. 25/26)</option>
              <option value="PTOI_1PCT">PToI — Monthly Prepayment of Tax on Income (1%)</option>
              <option value="TOI_ANNUAL">ToI — Annual Tax on Income (20% vs 1% Min Tax)</option>
            </NativeSelect>
            <NativeSelect value={taxYear} onChange={(e) => setTaxYear(e.target.value)}>
              <option value="2026">2026</option>
              <option value="2025">2025</option>
            </NativeSelect>
            <NativeSelect value={taxMonth} onChange={(e) => setTaxMonth(e.target.value)} disabled={formCode === 'TOI_ANNUAL'}>
              {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => (
                <option key={m} value={String(m)}>
                  {isKm ? `ខែទី ${String(m).padStart(2, '0')}` : `Month ${String(m).padStart(2, '0')}`}
                </option>
              ))}
            </NativeSelect>
            <Button onClick={() => computeMutation.mutate()} disabled={computeMutation.isPending}>
              <Calculator className="size-4" />
              {isKm ? 'គណនាទម្រង់ពន្ធ GDT' : 'Compute GDT Form'}
            </Button>
          </div>
        </Card>

        {activeFiling && (
          <Card>
            <CardHeader className="flex flex-row items-center justify-between gap-2">
              <div>
                <CardTitle className="khmer-safe">
                  {isKm ? activeFiling.title_km : activeFiling.title_en}
                </CardTitle>
                <p className="text-xs text-muted-foreground mt-0.5">
                  {activeFiling.gdt_code} · FX 1 USD = {Number(activeFiling.fx_rate_khr).toLocaleString()} KHR ·{' '}
                  {activeFiling.line_items?.invoice_count || 0} invoices / {activeFiling.line_items?.bill_count || 0} bills / {activeFiling.line_items?.payslip_count || 0} payslips
                </p>
              </div>
              <div className="flex items-center gap-2">
                <StatusBadge status={activeFiling.status} />
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => downloadAuthenticatedFile(`/accounting/tax-forms/${activeFiling.id}/pdf`, `GDT-${activeFiling.form_code}.pdf`).catch((e) => setErr(e.message))}
                >
                  <FileText className="size-3.5" /> {isKm ? 'បោះពុម្ពទម្រង់ PDF (EN/KM)' : 'Print Bilingual GDT PDF'}
                </Button>
              </div>
            </CardHeader>
            <CardContent>
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b bg-muted/40">
                      <th className="p-2 text-left">{isKm ? 'ប្រអប់' : 'Box'}</th>
                      <th className="p-2 text-left">{isKm ? 'បរិយាយ' : 'Line Item Description'}</th>
                      <th className="p-2 text-right">USD</th>
                      <th className="p-2 text-right">KHR (រៀល)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(activeFiling.line_items?.boxes || []).map((b) => (
                      <tr key={b.box} className="border-b last:border-0">
                        <td className="p-2 font-mono font-semibold">{b.box}</td>
                        <td className="p-2">{isKm ? `${b.label_km} (${b.label_en})` : `${b.label_en} · ${b.label_km}`}</td>
                        <td className="p-2 text-right font-mono">${Number(b.amount_usd).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</td>
                        <td className="p-2 text-right font-mono">{Number(b.amount_khr).toLocaleString(undefined, { maximumFractionDigits: 0 })} ៛</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader><CardTitle className="khmer-safe">{isKm ? 'ប្រវត្តិប្រកាសពន្ធ GDT' : 'Saved GDT Declarations'}</CardTitle></CardHeader>
          <CardContent><DataTable columns={filingCols} data={filings || []} /></CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle className="khmer-safe">{isKm ? 'សៀវភៅពន្ធលម្អិត' : 'Tax Ledger Transactions'}</CardTitle></CardHeader>
          <CardContent><DataTable columns={ledgerCols} data={taxLedger || []} /></CardContent>
        </Card>
      </div>
    </ErpShell>
  );
}
