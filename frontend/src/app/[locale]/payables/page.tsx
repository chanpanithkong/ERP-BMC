'use client';

import { useQuery } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { CreditCard } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Card, CardContent, CardHeader, CardTitle, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface ApBill {
  id: string;
  doc_no: string;
  bill_date: string;
  due_date: string;
  total_amount_base: string;
  balance_due_txn: string;
  match_status: string;
  status: string;
}

export default function PayablesPage() {
  const t = useTranslations('pages.payables');
  const { data: bills } = useQuery({ queryKey: ['ap-bills'], queryFn: () => apiFetch<ApBill[]>('/payables/bills') });

  const cols: ColumnDef<ApBill>[] = [
    { accessorKey: 'doc_no', header: 'Bill No' },
    { accessorKey: 'bill_date', header: 'Bill Date' },
    { accessorKey: 'due_date', header: 'Due Date' },
    { accessorKey: 'total_amount_base', header: 'Total ($)' },
    { accessorKey: 'balance_due_txn', header: 'Balance Due' },
    { accessorKey: 'match_status', header: '3-Way Match', cell: ({ row }) => <StatusBadge status={row.original.match_status} /> },
    { accessorKey: 'status', header: 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader icon={CreditCard} title={t('title')} description={t('desc')} />
        <Card>
          <CardHeader><CardTitle>Supplier Bills & Aging</CardTitle></CardHeader>
          <CardContent><DataTable data={bills || []} columns={cols} searchPlaceholder="Search supplier bills..." /></CardContent>
        </Card>
      </div>
    </ErpShell>
  );
}
