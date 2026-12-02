'use client';

import { useQuery } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { ArrowDownUp } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Card, CardContent, CardHeader, CardTitle, PageHeader, StatusBadge } from '@/components/ui/primitives';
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
  due_date: string;
  balance_due_txn: string;
  currency: string;
}

export default function ReceivablesPage() {
  const t = useTranslations('pages.receivables');
  const { data: receipts } = useQuery({ queryKey: ['ar-receipts'], queryFn: () => apiFetch<ArReceipt[]>('/receivables/receipts') });
  const { data: aging } = useQuery({ queryKey: ['ar-aging'], queryFn: () => apiFetch<ArAgingRow[]>('/receivables/aging') });

  const receiptCols: ColumnDef<ArReceipt>[] = [
    { accessorKey: 'doc_no', header: 'Receipt No' },
    { accessorKey: 'payment_date', header: 'Date' },
    { accessorKey: 'currency', header: 'CCY' },
    { accessorKey: 'amount_base', header: 'Amount ($)' },
    { accessorKey: 'status', header: 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
  ];

  const agingCols: ColumnDef<ArAgingRow>[] = [
    { accessorKey: 'doc_no', header: 'Invoice No' },
    { accessorKey: 'due_date', header: 'Due Date' },
    { accessorKey: 'currency', header: 'CCY' },
    { accessorKey: 'balance_due_txn', header: 'Open Balance' },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader icon={ArrowDownUp} title={t('title')} description={t('desc')} />
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader><CardTitle>Customer Receipts</CardTitle></CardHeader>
            <CardContent><DataTable data={receipts || []} columns={receiptCols} searchPlaceholder="Search receipts..." /></CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle>Open AR Aging Invoices</CardTitle></CardHeader>
            <CardContent><DataTable data={aging || []} columns={agingCols} searchPlaceholder="Search invoices..." /></CardContent>
          </Card>
        </div>
      </div>
    </ErpShell>
  );
}
