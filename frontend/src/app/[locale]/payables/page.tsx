'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { CreditCard } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, CardContent, CardHeader, CardTitle, NativeSelect, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface ApBill {
  id: string;
  doc_no: string;
  supplier_id: string;
  bill_date: string;
  due_date: string;
  total_amount_base: string;
  balance_due_txn: string;
  match_status: string;
  status: string;
}

export default function PayablesPage() {
  const t = useTranslations('pages.payables');
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [bankId, setBankId] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const { data: bills } = useQuery({ queryKey: ['ap-bills'], queryFn: () => apiFetch<ApBill[]>('/payables/bills') });
  const { data: banks } = useQuery({ queryKey: ['cash-accts-ap'], queryFn: () => apiFetch<Array<{ id: string; code: string; name_en: string }>>('/cash/accounts') });

  const payBill = useMutation({
    mutationFn: (bill: ApBill) =>
      apiFetch<{ doc_no: string; amount_base: string }>('/payables/payments', {
        method: 'POST',
        idempotencyKey: `ap-${bill.id}-${bill.balance_due_txn}`,
        body: JSON.stringify({
          payment_type: 'VENDOR_PAYMENT',
          partner_type: 'SUPPLIER',
          partner_id: bill.supplier_id,
          bank_account_id: bankId || banks?.[0]?.id,
          payment_date: new Date().toISOString().slice(0, 10),
          currency: 'USD',
          fx_rate_to_base: '1.00000000',
          amount_txn: bill.balance_due_txn,
          allocations: [{ target_id: bill.id, allocated_txn: bill.balance_due_txn }],
        }),
      }),
    onSuccess: (d) => {
      setErr('');
      setMsg(`Vendor payment ${d.doc_no} posted ($${d.amount_base}).`);
      qc.invalidateQueries({ queryKey: ['ap-bills'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const cols: ColumnDef<ApBill>[] = [
    { accessorKey: 'doc_no', header: isKm ? 'លេខវិក្កយបត្រ' : 'Bill No' },
    { accessorKey: 'bill_date', header: isKm ? 'កាលបរិច្ឆេទ' : 'Bill Date' },
    { accessorKey: 'due_date', header: isKm ? 'ថ្ងៃផុតកំណត់' : 'Due Date' },
    { accessorKey: 'total_amount_base', header: isKm ? 'សរុប ($)' : 'Total ($)' },
    { accessorKey: 'balance_due_txn', header: isKm ? 'នៅជំពាក់' : 'Balance Due' },
    { accessorKey: 'match_status', header: isKm ? 'ផ្ទៀងផ្ទាត់ ៣ ផ្លូវ' : '3-Way Match', cell: ({ row }) => <StatusBadge status={row.original.match_status} /> },
    { accessorKey: 'status', header: isKm ? 'ស្ថានភាព' : 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'act',
      header: isKm ? 'សកម្មភាព' : 'Action',
      cell: ({ row }) =>
        (row.original.status === 'POSTED' || row.original.status === 'PARTIALLY_PAID') && Number(row.original.balance_due_txn) > 0 ? (
          <Button size="sm" variant="secondary" disabled={!banks?.length || payBill.isPending} onClick={() => payBill.mutate(row.original)}>
            {isKm ? 'ទូទាត់វិក្កយបត្រ' : 'Pay Bill'}
          </Button>
        ) : null,
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={CreditCard}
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
        <Card>
          <CardHeader><CardTitle className="khmer-safe">{isKm ? 'វិក្កយបត្រអ្នកផ្គត់ផ្គង់ និងអាយុកាលបំណុល' : 'Supplier Bills & Aging'}</CardTitle></CardHeader>
          <CardContent><DataTable data={bills || []} columns={cols} searchPlaceholder={isKm ? 'ស្វែងរកវិក្កយបត្រអ្នកផ្គត់ផ្គង់...' : 'Search supplier bills...'} /></CardContent>
        </Card>
      </div>
    </ErpShell>
  );
}
