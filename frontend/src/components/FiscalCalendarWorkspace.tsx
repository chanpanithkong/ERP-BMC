'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { CalendarDays, Lock, LockOpen, Plus, RefreshCw } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, Input, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface PeriodRow {
  id: string;
  fiscal_year: number;
  period_no: number;
  period_code: string;
  start_date: string;
  end_date: string;
  status: string;
}

export function FiscalCalendarWorkspace({ mode = 'calendar' }: { mode?: 'calendar' | 'period-close' }) {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [fiscalYear, setFiscalYear] = useState(String(new Date().getFullYear() + 1));
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: periods = [], isLoading, refetch } = useQuery({
    queryKey: ['org-fiscal-periods'],
    queryFn: () => apiFetch<PeriodRow[]>('/org/periods'),
  });

  const generateYear = useMutation({
    mutationFn: () =>
      apiFetch<{ created: number }>('/org/periods/generate', {
        method: 'POST',
        body: JSON.stringify({ fiscal_year: Number(fiscalYear) }),
      }),
    onSuccess: (res) => {
      setErr('');
      setMsg(`Generated ${res.created} monthly periods for FY ${fiscalYear}.`);
      qc.invalidateQueries({ queryKey: ['org-fiscal-periods'] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const closePeriod = useMutation({
    mutationFn: (id: string) =>
      apiFetch<{ period_code: string; net_income_rolled_base?: string }>('/accounting/period-close', {
        method: 'POST',
        body: JSON.stringify({ period_id: id, close_pnl_to_retained_earnings: true }),
      }),
    onSuccess: (res) => {
      setErr('');
      setMsg(`Period ${res.period_code} closed cleanly.`);
      qc.invalidateQueries({ queryKey: ['org-fiscal-periods'] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const reopenPeriod = useMutation({
    mutationFn: (id: string) => apiFetch(`/org/periods/${id}/reopen`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      setMsg('Fiscal period reopened.');
      qc.invalidateQueries({ queryKey: ['org-fiscal-periods'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const columns: ColumnDef<PeriodRow>[] = [
    {
      accessorKey: 'period_code',
      header: isKm ? 'កូដការិយបរិច្ឆេទ' : 'Period Code',
      cell: ({ row }) => <span className="font-mono font-semibold">{row.original.period_code}</span>,
    },
    { accessorKey: 'fiscal_year', header: isKm ? 'ឆ្នាំសារពើពន្ធ' : 'Fiscal Year' },
    { accessorKey: 'start_date', header: isKm ? 'ថ្ងៃចាប់ផ្តើម' : 'Start Date' },
    { accessorKey: 'end_date', header: isKm ? 'ថ្ងៃបញ្ចប់' : 'End Date' },
    {
      accessorKey: 'status',
      header: isKm ? 'ស្ថានភាព' : 'Status',
      cell: ({ row }) => <StatusBadge status={row.original.status} />,
    },
    {
      id: 'act',
      header: isKm ? 'សកម្មភាព' : 'Actions',
      cell: ({ row }) => {
        const p = row.original;
        return (
          <div className="flex gap-1.5">
            {p.status === 'OPEN' ? (
              <Button size="xs" variant="destructive" onClick={() => closePeriod.mutate(p.id)}>
                <Lock className="size-3" />
                {isKm ? 'បិទ និងបូកចូលដើមគ្រា' : 'Close & Roll P&L'}
              </Button>
            ) : (
              <Button size="xs" variant="outline" onClick={() => reopenPeriod.mutate(p.id)}>
                <LockOpen className="size-3" />
                {isKm ? 'បើកឡើងវិញ' : 'Reopen'}
              </Button>
            )}
          </div>
        );
      },
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={CalendarDays}
          title={
            mode === 'period-close'
              ? isKm
                ? 'ការបិទបញ្ជីប្រចាំខែ/ឆ្នាំ (UI-GL-05)'
                : 'Accounting Period Close (UI-GL-05)'
              : isKm
                ? 'ប្រតិទិនសារពើពន្ធ (UI-ORG-04)'
                : 'Fiscal Calendar & Periods (UI-ORG-04)'
          }
          description="Generate 12 monthly fiscal periods, enforce period locks, and roll P&L into Retained Earnings (3200)"
          actions={
            <Button variant="outline" size="sm" onClick={() => refetch()}>
              <RefreshCw className="size-3.5" />
              Refresh
            </Button>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Card className="p-5">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              generateYear.mutate();
            }}
            className="flex flex-wrap items-end gap-3"
          >
            <div className="space-y-1">
              <label className="text-xs font-medium text-muted-foreground">Fiscal Year to Generate (12 Months)</label>
              <Input type="number" min="2020" max="2050" value={fiscalYear} onChange={(e) => setFiscalYear(e.target.value)} className="w-40" />
            </div>
            <Button type="submit" disabled={generateYear.isPending}>
              <Plus className="size-3.5" />
              {generateYear.isPending ? 'Generating...' : 'Generate 12 Monthly Periods'}
            </Button>
          </form>
        </Card>

        {isLoading ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">Loading periods...</Card>
        ) : (
          <DataTable columns={columns} data={periods} />
        )}
      </div>
    </ErpShell>
  );
}
