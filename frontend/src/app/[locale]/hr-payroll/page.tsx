'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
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

const empCols: ColumnDef<EmployeeRow>[] = [
  { accessorKey: 'emp_code', header: 'Emp Code' },
  { accessorKey: 'full_name_en', header: 'Name (EN)' },
  { accessorKey: 'full_name_km', header: 'Name (KM)' },
  { accessorKey: 'position_title', header: 'Position' },
  { accessorKey: 'nssf_no', header: 'NSSF No' },
  { accessorKey: 'tax_dependents', header: 'Dependents' },
  { accessorKey: 'base_salary', header: 'Base Salary ($)' },
];

export default function HrPayrollPage() {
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

  const runCols: ColumnDef<PayRunRow>[] = [
    { accessorKey: 'run_code', header: 'Run Code' },
    { accessorKey: 'total_gross_base', header: 'Gross ($)' },
    { accessorKey: 'total_nssf_ee_base', header: 'NSSF EE ($)' },
    { accessorKey: 'total_nssf_er_base', header: 'NSSF ER ($)' },
    { accessorKey: 'total_tos_base', header: 'ToS Tax ($)' },
    { accessorKey: 'total_net_base', header: 'Net Pay ($)' },
    { accessorKey: 'status', header: 'Status' },
    {
      id: 'act',
      header: 'SoD Action',
      cell: ({ row }) =>
        row.original.status === 'PENDING_APPROVAL' ? (
          <button
            onClick={() => approveRun.mutate(row.original.id)}
            className="rounded bg-emerald-600 px-2 py-1 text-[11px] font-semibold text-white"
          >
            Approve & Post GL
          </button>
        ) : null,
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold">HR & Cambodia Payroll (M17–M18)</h1>
            <p className="text-xs text-muted-foreground">
              Effective-Dated NSSF (KHR 600k–1.5M, Prakas 234/26) & Progressive Tax on Salary (ToS)
            </p>
          </div>
          <div className="flex items-center gap-2">
            <input
              value={fxRate}
              onChange={(e) => setFxRate(e.target.value)}
              className="w-32 rounded border border-border bg-card px-2 py-1.5 text-xs"
              aria-label="Payroll FX Rate"
            />
            <button
              onClick={() => computeRun.mutate()}
              className="rounded bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground"
            >
              Compute Dec 2026 Payroll
            </button>
          </div>
        </div>

        {err && <div className="rounded border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-700">{err}</div>}

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">Payroll Runs</h2>
          <DataTable columns={runCols} data={runs || []} />
        </div>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">Employee Directory</h2>
          <DataTable columns={empCols} data={employees || []} />
        </div>
      </div>
    </ErpShell>
  );
}
