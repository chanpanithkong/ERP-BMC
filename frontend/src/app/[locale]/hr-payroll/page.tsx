'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { FileText, Wallet } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Input, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { apiFetch, downloadAuthenticatedFile } from '@/lib/api';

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
  const isKm = useLocale() === 'km';
  const t = useTranslations('pages.hrPayroll');
  const tCommon = useTranslations('common');
  const qc = useQueryClient();
  const [fxRate, setFxRate] = useState('4050.00000000');
  const [err, setErr] = useState('');

  const { data: employees } = useQuery({ queryKey: ['hr-employees'], queryFn: () => apiFetch<EmployeeRow[]>('/hr/employees') });
  const { data: runs } = useQuery({ queryKey: ['pay-runs'], queryFn: () => apiFetch<PayRunRow[]>('/payroll/runs') });
  const { data: statutory } = useQuery({ queryKey: ['pay-stat'], queryFn: () => apiFetch<Array<{ id: string; config_name: string; effective_from: string; nssf_wage_floor_khr: string; nssf_wage_ceiling_khr: string; nssf_occ_risk_er_pct: string; nssf_health_er_pct: string; nssf_pension_er_pct: string; nssf_pension_ee_pct: string; tos_dependent_relief_khr: string }>>('/payroll/statutory') });
  const { data: payslips } = useQuery({ queryKey: ['pay-slips'], queryFn: () => apiFetch<Array<{ id: string; emp_code: string; full_name_en: string; gross_khr: string; tos_khr: string; net_pay_base: string }>>('/payroll/payslips') });
  const { data: holidays } = useQuery({ queryKey: ['hr-holidays'], queryFn: () => apiFetch<Array<{ id: string; holiday_date: string; name_en: string; name_km: string }>>('/hr/holidays') });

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

        <div className="rounded-xl border bg-card p-4 text-xs space-y-2">
          <h3 className="text-sm font-semibold khmer-safe">{isKm ? 'ប័ណ្ណបើកប្រាក់ខែបុគ្គលិក (PDF ពីរភាសា)' : 'Employee Payslips (Bilingual PDF)'}</h3>
          {!payslips || payslips.length === 0 ? (
            <p className="text-muted-foreground">{isKm ? 'គណនាដំណើរការបើកប្រាក់ខែ ដើម្បីបង្កើតប័ណ្ណបើកប្រាក់ខែបុគ្គលិក។' : 'Compute a payroll run to generate employee payslips.'}</p>
          ) : (
            <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
              {payslips.slice(0, 12).map((s) => (
                <div key={s.id} className="flex items-center justify-between rounded-lg border px-3 py-2">
                  <div>
                    <p className="font-medium">{s.emp_code} — {s.full_name_en}</p>
                    <p className="text-muted-foreground font-mono">
                      {isKm ? 'សុទ្ធ' : 'Net'} ${s.net_pay_base} · {isKm ? 'ពន្ធប្រាក់បៀវត្ស' : 'ToS'} {Number(s.tos_khr).toLocaleString()} KHR
                    </p>
                  </div>
                  <Button
                    size="sm"
                    variant="outline"
                    onClick={() => downloadAuthenticatedFile(`/documents/payslip/${s.id}/pdf`, `${s.emp_code}-payslip.pdf`).catch((e) => setErr(e.message))}
                  >
                    <FileText className="size-3.5" /> PDF
                  </Button>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="grid gap-4 lg:grid-cols-2">
          <div className="rounded-xl border bg-card p-4 text-xs space-y-2">
            <h3 className="text-sm font-semibold khmer-safe">{isKm ? 'ការកំណត់ ប.ស.ស. និងពន្ធប្រាក់បៀវត្សកម្ពុជា' : 'Cambodia Statutory NSSF & ToS Config'}</h3>
            {statutory?.map((s) => (
              <div key={s.id} className="space-y-1">
                <p className="font-medium">{s.config_name} ({isKm ? 'មានប្រសិទ្ធភាព៖' : 'Effective:'} {s.effective_from})</p>
                <p className="text-muted-foreground">
                  {isKm ? 'កម្រិតទាប ប.ស.ស.៖' : 'NSSF Floor:'} {Number(s.nssf_wage_floor_khr).toLocaleString()} KHR · {isKm ? 'កម្រិតខ្ពស់៖' : 'Ceiling:'} {Number(s.nssf_wage_ceiling_khr).toLocaleString()} KHR · {isKm ? 'ប្រាក់កាត់បន្ថយបន្ទុកគ្រួសារ៖' : 'Dependent Rebate:'} {Number(s.tos_dependent_relief_khr).toLocaleString()} KHR
                </p>
                <p className="text-muted-foreground">
                  {isKm ? 'អត្រា ប.ស.ស.៖ ហានិភ័យការងារ' : 'NSSF Rates: Occ Risk'} {s.nssf_occ_risk_er_pct}% ER · {isKm ? 'ថែទាំសុខភាព' : 'Health'} {s.nssf_health_er_pct}% ER · {isKm ? 'សោធននិវត្តន៍' : 'Pension'} {s.nssf_pension_ee_pct}% EE / {s.nssf_pension_er_pct}% ER
                </p>
              </div>
            ))}
          </div>
          <div className="rounded-xl border bg-card p-4 text-xs space-y-2">
            <h3 className="text-sm font-semibold khmer-safe">{isKm ? 'ប្រតិទិនថ្ងៃឈប់សម្រាកសាធារណៈ' : 'Public Holidays Calendar'} ({holidays?.length || 0})</h3>
            {holidays?.length ? (
              holidays.map((h) => (
                <div key={h.id} className="flex justify-between border-b py-1 last:border-0">
                  <span>{isKm ? `${h.name_km} (${h.name_en})` : `${h.name_en} (${h.name_km})`}</span>
                  <span className="font-mono">{h.holiday_date}</span>
                </div>
              ))
            ) : (
              <p className="text-muted-foreground">{isKm ? 'មិនទាន់មានថ្ងៃឈប់សម្រាកត្រូវបានកំណត់នៅឡើយទេ។' : 'No holidays configured yet.'}</p>
            )}
          </div>
        </div>
      </div>
    </ErpShell>
  );
}
