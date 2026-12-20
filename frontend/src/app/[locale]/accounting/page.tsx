'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Calculator, Plus } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, Modal, PageHeader, Select, StatusBadge } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface CoaRow {
  id: string;
  code: string;
  name_en: string;
  name_km: string;
  account_type: string;
  normal_balance: string;
}

interface JeRow {
  id: string;
  je_no: string;
  posting_date: string;
  source_type: string | null;
  description: string;
  total_debit_base: string;
  total_credit_base: string;
  status: string;
}

export default function AccountingPage() {
  const t = useTranslations('pages.accounting');
  const tCommon = useTranslations('common');
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [drAcct, setDrAcct] = useState('6210');
  const [crAcct, setCrAcct] = useState('1120');
  const [amount, setAmount] = useState('100.0000');
  const [desc, setDesc] = useState('');
  const [closingRate, setClosingRate] = useState('0.00024500');
  const [jeModalOpen, setJeModalOpen] = useState(false);
  const [fxMsg, setFxMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: coa } = useQuery({ queryKey: ['acc-coa'], queryFn: () => apiFetch<CoaRow[]>('/accounting/accounts') });
  const { data: journals } = useQuery({ queryKey: ['acc-je'], queryFn: () => apiFetch<JeRow[]>('/accounting/journals') });
  const { data: periods } = useQuery({ queryKey: ['org-periods-acc'], queryFn: () => apiFetch<Array<{ id: string; period_code: string; status: string }>>('/org/periods') });
  const { data: postingRules } = useQuery({
    queryKey: ['acc-rules'],
    queryFn: () => apiFetch<Array<{ code: string; event: string; dr: string; cr: string }>>('/accounting/posting-rules'),
  });
  const { data: tb } = useQuery({
    queryKey: ['acc-tb'],
    queryFn: () => apiFetch<{ total_debit: string; total_credit: string; balanced: boolean }>('/accounting/statements/trial-balance'),
  });
  const { data: taxLedger } = useQuery({
    queryKey: ['acc-tax-ledger'],
    queryFn: () => apiFetch<Array<{ id: string; tax_type: string; source_doc_type: string; posting_date: string; taxable_base: string; tax_amount_base: string }>>('/accounting/tax-ledger'),
  });

  const reverseJe = useMutation({
    mutationFn: (id: string) =>
      apiFetch<{ je_no: string }>(`/accounting/journals/${id}/reverse`, {
        method: 'POST',
        body: JSON.stringify({ reversal_date: new Date().toISOString().slice(0, 10), reason: 'User reversal from GL Ledger' }),
      }),
    onSuccess: (d) => {
      setErr('');
      setFxMsg(`Reversal journal ${d.je_no} posted.`);
      qc.invalidateQueries({ queryKey: ['acc-je'] });
      qc.invalidateQueries({ queryKey: ['acc-tb'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const runFxReval = useMutation({
    mutationFn: () =>
      apiFetch<{ currency: string; gain_loss_base: string }>('/accounting/fx-revaluation', {
        method: 'POST',
        body: JSON.stringify({ reval_date: new Date().toISOString().slice(0, 10), currency: 'KHR', closing_rate: closingRate }),
      }),
    onSuccess: (d) => {
      setErr('');
      setFxMsg(`FX Revaluation ${d.currency} posted (Gain/Loss: $${d.gain_loss_base})`);
      qc.invalidateQueries({ queryKey: ['acc-je'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const closePeriod = useMutation({
    mutationFn: (periodId: string) =>
      apiFetch<{ period_code: string; net_income_rolled_base: string }>('/accounting/period-close', {
        method: 'POST',
        body: JSON.stringify({ period_id: periodId, close_pnl_to_retained_earnings: true }),
      }),
    onSuccess: (d) => {
      setErr('');
      setFxMsg(`Period ${d.period_code} LOCKED (Rolled Net Income: $${d.net_income_rolled_base})`);
      qc.invalidateQueries({ queryKey: ['org-periods-acc'] });
      qc.invalidateQueries({ queryKey: ['acc-je'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const postJe = useMutation({
    mutationFn: () =>
      apiFetch('/accounting/journals/post', {
        method: 'POST',
        body: JSON.stringify({
          posting_date: new Date().toISOString().slice(0, 10),
          description: desc || 'Manual Journal Entry',
          lines: [
            { account_code: drAcct, debit_base: amount, credit_base: '0' },
            { account_code: crAcct, debit_base: '0', credit_base: amount },
          ],
        }),
      }),
    onSuccess: () => {
      setErr('');
      setDesc('');
      qc.invalidateQueries({ queryKey: ['acc-je'] });
      qc.invalidateQueries({ queryKey: ['acc-tb'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const coaCols: ColumnDef<CoaRow>[] = [
    { accessorKey: 'code', header: t('code'), cell: ({ row }) => <span className="font-mono font-semibold">{row.original.code}</span> },
    { accessorKey: 'name_en', header: t('acctEn') },
    { accessorKey: 'name_km', header: t('acctKm') },
    { accessorKey: 'account_type', header: t('type'), cell: ({ row }) => <Badge tone="primary">{row.original.account_type}</Badge> },
    { accessorKey: 'normal_balance', header: t('normal') },
  ];

  const jeCols: ColumnDef<JeRow>[] = [
    { accessorKey: 'je_no', header: t('jeNo'), cell: ({ row }) => <span className="font-mono font-semibold">{row.original.je_no}</span> },
    { accessorKey: 'posting_date', header: tCommon('date') },
    { accessorKey: 'source_type', header: t('source'), cell: ({ row }) => row.original.source_type || 'MANUAL' },
    { accessorKey: 'description', header: tCommon('description') },
    { accessorKey: 'total_debit_base', header: t('debit'), cell: ({ row }) => <span className="tabular">${Number(row.original.total_debit_base).toFixed(2)}</span> },
    { accessorKey: 'total_credit_base', header: t('credit'), cell: ({ row }) => <span className="tabular">${Number(row.original.total_credit_base).toFixed(2)}</span> },
    { accessorKey: 'status', header: tCommon('status'), cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'act',
      header: tCommon('actions'),
      cell: ({ row }) =>
        row.original.status === 'POSTED' ? (
          <Button size="sm" variant="outline" onClick={() => reverseJe.mutate(row.original.id)}>
            Reverse
          </Button>
        ) : null,
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={Calculator}
          title={t('title')}
          description={t('desc')}
          actions={
            <div className="flex flex-wrap items-center gap-2">
              {tb && (
                <div className="flex items-center gap-2 rounded-full border bg-card px-4 py-2 text-xs shadow-sm">
                  <span className="text-muted-foreground">{t('trialBalance')}:</span>
                  <strong className="tabular">Dr ${Number(tb.total_debit).toFixed(2)}</strong>
                  <span>=</span>
                  <strong className="tabular">Cr ${Number(tb.total_credit).toFixed(2)}</strong>
                  <Badge tone={tb.balanced ? 'success' : 'danger'}>{tb.balanced ? t('balanced') : t('unbalanced')}</Badge>
                </div>
              )}
              <Button onClick={() => setJeModalOpen(true)}>
                <Plus className="size-4" />
                {t('postJe')}
              </Button>
            </div>
          }
        />

        {err && <Alert tone="danger">{err}</Alert>}
        {fxMsg && <Alert tone="success">{fxMsg}</Alert>}

        <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold khmer-safe">{isKm ? 'អត្រាប្តូរប្រាក់បិទគ្រា KHR៖' : 'KHR Closing FX Rate:'}</span>
            <Input value={closingRate} onChange={(e) => setClosingRate(e.target.value)} className="w-36 font-mono text-xs" />
            <Button size="sm" variant="outline" onClick={() => runFxReval.mutate()}>
              {isKm ? 'គណនាឡើងវិញ FX (PR-28)' : 'Run FX Revaluation (PR-28)'}
            </Button>
          </div>
          {periods?.find((p) => p.status === 'OPEN') && (
            <Button
              size="sm"
              variant="secondary"
              onClick={() => closePeriod.mutate(periods.find((p) => p.status === 'OPEN')!.id)}
            >
              {isKm
                ? `បិទ និងចាក់សោការិយបរិច្ឆេទ ${periods.find((p) => p.status === 'OPEN')!.period_code} → ប្រាក់ចំណេញរក្សាទុក`
                : `Lock & Close ${periods.find((p) => p.status === 'OPEN')!.period_code} → Retained Earnings`}
            </Button>
          )}
        </Card>

        <Modal open={jeModalOpen} onClose={() => setJeModalOpen(false)} title={t('postJe')} size="lg">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              postJe.mutate(undefined, { onSuccess: () => setJeModalOpen(false) });
            }}
            className="grid gap-4 sm:grid-cols-2"
          >
            {err && (
              <div className="sm:col-span-2">
                <Alert tone="danger">{err}</Alert>
              </div>
            )}
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{t('debitCode')}</label>
              {coa && coa.length > 0 ? (
                <Select
                  value={drAcct}
                  onChange={setDrAcct}
                  options={coa.map((a) => ({ value: a.code, label: `Dr: ${a.code} — ${a.name_en}` }))}
                />
              ) : (
                <Input value={drAcct} onChange={(e) => setDrAcct(e.target.value)} placeholder={t('debitCode')} />
              )}
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{t('creditCode')}</label>
              {coa && coa.length > 0 ? (
                <Select
                  value={crAcct}
                  onChange={setCrAcct}
                  options={coa.map((a) => ({ value: a.code, label: `Cr: ${a.code} — ${a.name_en}` }))}
                />
              ) : (
                <Input value={crAcct} onChange={(e) => setCrAcct(e.target.value)} placeholder={t('creditCode')} />
              )}
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{tCommon('amount')} (USD)</label>
              <Input type="number" step="any" value={amount} onChange={(e) => setAmount(e.target.value)} placeholder={tCommon('amount')} required />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{tCommon('description')}</label>
              <Input value={desc} onChange={(e) => setDesc(e.target.value)} placeholder={tCommon('description')} required />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4 sm:col-span-2">
              <Button type="button" variant="outline" onClick={() => setJeModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={postJe.isPending}>
                {postJe.isPending ? 'Posting...' : t('postJe')}
              </Button>
            </div>
          </form>
        </Modal>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('postedJournals')}</h2>
          <DataTable columns={jeCols} data={journals || []} />
        </div>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('coaTitle')}</h2>
          <DataTable columns={coaCols} data={coa || []} />
        </div>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold khmer-safe">
            {isKm ? 'ឧបសម្ព័ន្ធ F — ច្បាប់កត់ត្រាស្វ័យប្រវត្តិ ២៨ (PR-01..PR-28)' : 'SRS Appendix F — 28 Automated GL Posting Rules (PR-01..PR-28)'}
          </h2>
          <DataTable
            columns={[
              { accessorKey: 'code', header: isKm ? 'កូដច្បាប់' : 'Rule' },
              { accessorKey: 'event', header: isKm ? 'ព្រឹត្តិការណ៍អាជីវកម្ម' : 'Business Event' },
              { accessorKey: 'dr', header: isKm ? 'ឥណពន្ធ (Dr)' : 'Debit (Dr)' },
              { accessorKey: 'cr', header: isKm ? 'ឥណទាន (Cr)' : 'Credit (Cr)' },
            ]}
            data={postingRules || []}
          />
        </div>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">Cambodia GDT Tax Ledger ({taxLedger?.length || 0})</h2>
          <DataTable
            columns={[
              { accessorKey: 'posting_date', header: tCommon('date') },
              { accessorKey: 'tax_type', header: 'Tax Type', cell: ({ row }) => <Badge tone="info">{row.original.tax_type}</Badge> },
              { accessorKey: 'source_doc_type', header: 'Source' },
              { accessorKey: 'taxable_base', header: 'Taxable Base ($)', cell: ({ row }) => <span className="tabular">${Number(row.original.taxable_base).toFixed(2)}</span> },
              { accessorKey: 'tax_amount_base', header: 'Tax Amount ($)', cell: ({ row }) => <span className="tabular font-semibold">${Number(row.original.tax_amount_base).toFixed(2)}</span> },
            ]}
            data={taxLedger || []}
          />
        </div>
      </div>
    </ErpShell>
  );
}
