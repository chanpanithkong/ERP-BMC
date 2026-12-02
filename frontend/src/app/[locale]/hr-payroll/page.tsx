'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Wallet } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Input, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface EmployeeRow {
  id: string;
  emp_code: string;
  full_name_en: string;
  full_name_km: string;
  position_title: string;
  nssf_no: string | null;
  tax_dependents: number;
  base_salary: string;
}

interface PayRunRow {
  id: string;
  run_code: string;
  pay_year: number;
  pay_month: number;
  total_gross_base: string;
  total_nssf_ee_base: string;
  total_nssf_er_base: string;
  total_tos_base: string;
  total_net_base: string;
  status: string;
}

export default function HrPayrollPage() {
  const t = useTranslations('pages.hrPayroll');
  const tCommon = useTranslations('common');
  const qc = useQueryClient();
  const [fxRate, setFxRate] = useState('4050.00000000');
  const [err, setErr] = useState('');

  const { data: employees } = useQuery({ queryKey: ['hr-employees'], queryFn: () => apiFetch<EmployeeRow[]>('/hr/employees') });
  const { data: runs } = useQuery({ queryKey: ['pay-runs'], queryFn: () => apiFetch<PayRunRow[]>('/payroll/runs') });

  const computeRun = useMutation({
    mutationFn: () =>
      apiFetch('/payroll/runs/compute', {
        method: 'POST',
        body: JSON.stringify({ pay_year: 2026, pay_month: 12, fx_rate_usd_khr: fxRate }),
      }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['pay-runs'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const approveRun = useMutation({
    mutationFn: (id: string) => apiFetch(`/payroll/runs/${id}/approve-post?posting_date=2026-12-02`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['pay-runs'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const empCols: ColumnDef<EmployeeRow>[] = [
    { accessorKey: 'emp_code', header: t('empCode'), cell: ({ row }) => <span className="font-mono font-semibold">{row.original.emp_code}</span> },
    { accessorKey: 'full_name_en', header: t('nameEn') },
    { accessorKey: 'full_name_km', header: t('nameKm') },
    { accessorKey: 'position_title', header: t('position') },
    { accessorKey: 'nssf_no', header: t('nssfNo') },
    { accessorKey: 'tax_dependents', header: t('dependents') },
    { accessorKey: 'base_salary', header: t('baseSalary'), cell: ({ row }) => <span className="tabular">{row.original.base_salary}</span> },
  ];

  const runCols: ColumnDef<PayRunRow>[] = [
    { accessorKey: 'run_code', header: t('runCode'), cell: ({ row }) => <span className="font-mono font-semibold">{row.original.run_code}</span> },
    { accessorKey: 'total_gross_base', header: t('gross'), cell: ({ row }) => <span className="tabular">${Number(row.original.total_gross_base).toFixed(2)}</span> },
    { accessorKey: 'total_nssf_ee_base', header: t('nssfEe'), cell: ({ row }) => <span className="tabular">${Number(row.original.total_nssf_ee_base).toFixed(2)}</span> },
    { accessorKey: 'total_nssf_er_base', header: t('nssfEr'), cell: ({ row }) => <span className="tabular">${Number(row.original.total_nssf_er_base).toFixed(2)}</span> },
    { accessorKey: 'total_tos_base', header: t('tosTax'), cell: ({ row }) => <span className="tabular">${Number(row.original.total_tos_base).toFixed(2)}</span> },
    { accessorKey: 'total_net_base', header: t('netPay'), cell: ({ row }) => <span className="tabular font-semibold">${Number(row.original.total_net_base).toFixed(2)}</span> },
    { accessorKey: 'status', header: tCommon('status'), cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'act',
      header: t('sodAction'),
      cell: ({ row }) =>
        row.original.status === 'PENDING_APPROVAL' ? (
          <Button size="sm" variant="success" onClick={() => approveRun.mutate(row.original.id)}>
            {t('approvePost')}
          </Button>
        ) : null,
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={Wallet}
          title={t('title')}
          description={t('desc')}
          actions={
            <div className="flex items-center gap-2">
              <Input value={fxRate} onChange={(e) => setFxRate(e.target.value)} className="w-36 font-mono text-xs" />
              <Button onClick={() => computeRun.mutate()}>{t('computeBtn')}</Button>
            </div>
          }
        />

        {err && <Alert tone="danger">{err}</Alert>}

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('runsTitle')}</h2>
          <DataTable columns={runCols} data={runs || []} />
        </div>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('empTitle')}</h2>
          <DataTable columns={empCols} data={employees || []} />
        </div>
      </div>
    </ErpShell>
  );
}
