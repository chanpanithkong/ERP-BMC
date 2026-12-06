'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { ArrowDownUp } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, CardContent, CardHeader, CardTitle, NativeSelect, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface ArReceipt {
  id: string;
  doc_no: string;
  payment_date: string;
  currency: string;
  amount_base: string;
  status: string;
}

interface ArAgingRow {
  id: string;
  doc_no: string;
  customer_id: string;
  due_date: string;
  balance_due_txn: string;
  currency: string;
}

export default function ReceivablesPage() {
  const t = useTranslations('pages.receivables');
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [bankId, setBankId] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const { data: receipts } = useQuery({ queryKey: ['ar-receipts'], queryFn: () => apiFetch<ArReceipt[]>('/receivables/receipts') });
  const { data: aging } = useQuery({ queryKey: ['ar-aging'], queryFn: () => apiFetch<ArAgingRow[]>('/receivables/aging') });
  const { data: banks } = useQuery({ queryKey: ['cash-accts-ar'], queryFn: () => apiFetch<Array<{ id: string; code: string; name_en: string }>>('/cash/accounts') });

  const receiveFull = useMutation({
    mutationFn: (inv: ArAgingRow) =>
      apiFetch<{ doc_no: string; amount_base: string }>('/receivables/receipts', {
        method: 'POST',
        idempotencyKey: `ar-${inv.id}-${inv.balance_due_txn}`,
        body: JSON.stringify({
          payment_type: 'RECEIPT',
          partner_type: 'CUSTOMER',
          partner_id: inv.customer_id,
          bank_account_id: bankId || banks?.[0]?.id,
          payment_date: new Date().toISOString().slice(0, 10),
          currency: inv.currency,
          fx_rate_to_base: '1.00000000',
          amount_txn: inv.balance_due_txn,
          allocations: [{ target_id: inv.id, allocated_txn: inv.balance_due_txn }],
        }),
      }),
    onSuccess: (d) => {
      setErr('');
      setMsg(`Customer receipt ${d.doc_no} posted ($${d.amount_base}).`);
      qc.invalidateQueries({ queryKey: ['ar-receipts'] });
      qc.invalidateQueries({ queryKey: ['ar-aging'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const receiptCols: ColumnDef<ArReceipt>[] = [
    { accessorKey: 'doc_no', header: isKm ? 'លេខបង្កាន់ដៃ' : 'Receipt No' },
    { accessorKey: 'payment_date', header: isKm ? 'កាលបរិច្ឆេទ' : 'Date' },
    { accessorKey: 'currency', header: isKm ? 'រូបិយប័ណ្ណ' : 'CCY' },
    { accessorKey: 'amount_base', header: isKm ? 'ទឹកប្រាក់ ($)' : 'Amount ($)' },
    { accessorKey: 'status', header: isKm ? 'ស្ថានភាព' : 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
  ];

  const agingCols: ColumnDef<ArAgingRow>[] = [
    { accessorKey: 'doc_no', header: isKm ? 'លេខវិក្កយបត្រ' : 'Invoice No' },
    { accessorKey: 'due_date', header: isKm ? 'ថ្ងៃផុតកំណត់' : 'Due Date' },
    { accessorKey: 'currency', header: isKm ? 'រូបិយប័ណ្ណ' : 'CCY' },
    { accessorKey: 'balance_due_txn', header: isKm ? 'សមតុល្យនៅខ្វះ' : 'Open Balance' },
    {
      id: 'act',
      header: isKm ? 'សកម្មភាព' : 'Action',
      cell: ({ row }) => (
        <Button size="sm" variant="success" disabled={!banks?.length || receiveFull.isPending} onClick={() => receiveFull.mutate(row.original)}>
          {isKm ? 'ទទួលប្រាក់គ្រប់' : 'Receive Full'}
        </Button>
      ),
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={ArrowDownUp}
          title={t('title')}
          description={t('desc')}
          actions={
            banks?.length ? (
              <NativeSelect value={bankId || banks[0]?.id || ''} onChange={(e) => setBankId(e.target.value)} className="w-56">
                {banks.map((b) => <option key={b.id} value={b.id}>{b.code} — {b.name_en}</option>)}
              </NativeSelect>
            ) : null
          }
        />
        {err && <Alert tone="danger">{err}</Alert>}
        {msg && <Alert tone="success">{msg}</Alert>}
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader><CardTitle className="khmer-safe">{isKm ? 'បង្កាន់ដៃទទួលប្រាក់ពីអតិថិជន' : 'Customer Receipts'}</CardTitle></CardHeader>
            <CardContent><DataTable data={receipts || []} columns={receiptCols} searchPlaceholder={isKm ? 'ស្វែងរកបង្កាន់ដៃ...' : 'Search receipts...'} /></CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="khmer-safe">{isKm ? 'វិក្កយបត្រត្រូវទទួលដែលនៅជំពាក់' : 'Open AR Aging Invoices'}</CardTitle></CardHeader>
            <CardContent><DataTable data={aging || []} columns={agingCols} searchPlaceholder={isKm ? 'ស្វែងរកវិក្កយបត្រ...' : 'Search invoices...'} /></CardContent>
          </Card>
        </div>
      </div>
    </ErpShell>
  );
}
