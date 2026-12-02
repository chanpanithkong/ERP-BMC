'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Calculator } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, PageHeader, StatusBadge } from '@/components/ui/primitives';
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
  const qc = useQueryClient();
  const [drAcct, setDrAcct] = useState('6210');
  const [crAcct, setCrAcct] = useState('1120');
  const [amount, setAmount] = useState('100.0000');
  const [desc, setDesc] = useState('');
  const [err, setErr] = useState('');

  const { data: coa } = useQuery({ queryKey: ['acc-coa'], queryFn: () => apiFetch<CoaRow[]>('/accounting/accounts') });
  const { data: journals } = useQuery({ queryKey: ['acc-je'], queryFn: () => apiFetch<JeRow[]>('/accounting/journals') });
  const { data: postingRules } = useQuery({
    queryKey: ['acc-rules'],
    queryFn: () => apiFetch<Array<{ code: string; event: string; dr: string; cr: string }>>('/accounting/posting-rules'),
  });
  const { data: tb } = useQuery({
    queryKey: ['acc-tb'],
    queryFn: () => apiFetch<{ total_debit: string; total_credit: string; balanced: boolean }>('/accounting/statements/trial-balance'),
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
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={Calculator}
          title={t('title')}
          description={t('desc')}
          actions={
            tb && (
              <div className="flex items-center gap-2 rounded-full border bg-card px-4 py-2 text-xs shadow-sm">
                <span className="text-muted-foreground">{t('trialBalance')}:</span>
                <strong className="tabular">Dr ${Number(tb.total_debit).toFixed(2)}</strong>
                <span>=</span>
                <strong className="tabular">Cr ${Number(tb.total_credit).toFixed(2)}</strong>
                <Badge tone={tb.balanced ? 'success' : 'danger'}>{tb.balanced ? t('balanced') : t('unbalanced')}</Badge>
              </div>
            )
          }
        />

        {err && <Alert tone="danger">{err}</Alert>}

        <Card className="p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              postJe.mutate();
            }}
            className="grid gap-3 sm:grid-cols-5"
          >
            <Input value={drAcct} onChange={(e) => setDrAcct(e.target.value)} placeholder={t('debitCode')} />
            <Input value={crAcct} onChange={(e) => setCrAcct(e.target.value)} placeholder={t('creditCode')} />
            <Input value={amount} onChange={(e) => setAmount(e.target.value)} placeholder={tCommon('amount')} />
            <Input value={desc} onChange={(e) => setDesc(e.target.value)} placeholder={tCommon('description')} />
            <Button type="submit">{t('postJe')}</Button>
          </form>
        </Card>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('postedJournals')}</h2>
          <DataTable columns={jeCols} data={journals || []} />
        </div>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('coaTitle')}</h2>
          <DataTable columns={coaCols} data={coa || []} />
        </div>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">SRS Appendix F — 28 Automated GL Posting Rules (PR-01..PR-28)</h2>
          <DataTable
            columns={[
              { accessorKey: 'code', header: 'Rule' },
              { accessorKey: 'event', header: 'Business Event' },
              { accessorKey: 'dr', header: 'Debit (Dr)' },
              { accessorKey: 'cr', header: 'Credit (Cr)' },
            ]}
            data={postingRules || []}
          />
        </div>
      </div>
    </ErpShell>
  );
}
