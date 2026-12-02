'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Lock, Unlock } from 'lucide-react';
import { ErpShell } from '@/components/ErpShell';
import { apiFetch } from '@/lib/api';

interface CompanyRow {
  id: string;
  code: string;
  legal_name_en: string;
  legal_name_km: string;
  vat_tin: string | null;
  base_currency: string;
  base_currency_locked: boolean;
}

interface PeriodRow {
  id: string;
  fiscal_year: number;
  period_code: string;
  start_date: string;
  end_date: string;
  status: string;
}

export default function OrgPage() {
  const qc = useQueryClient();
  const { data: companies } = useQuery({ queryKey: ['org-companies'], queryFn: () => apiFetch<CompanyRow[]>('/org/companies') });
  const { data: periods } = useQuery({ queryKey: ['org-periods'], queryFn: () => apiFetch<PeriodRow[]>('/org/periods') });

  const closePeriod = useMutation({
    mutationFn: (id: string) => apiFetch(`/org/periods/${id}/close`, { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['org-periods'] }),
  });

  const reopenPeriod = useMutation({
    mutationFn: (id: string) => apiFetch(`/org/periods/${id}/reopen`, { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['org-periods'] }),
  });

  return (
    <ErpShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-bold">Organization & Fiscal Periods (M03)</h1>
          <p className="text-xs text-muted-foreground">Legal Entities, Cambodia GDT VAT TIN, Branches & Period Locks</p>
        </div>

        <div className="grid gap-4 md:grid-cols-2">
          {companies?.map((c) => (
            <div key={c.id} className="rounded-xl border border-border bg-card p-4">
              <div className="flex items-center justify-between">
                <span className="rounded bg-primary/10 px-2 py-0.5 text-xs font-bold text-primary">{c.code}</span>
                <span className="text-xs text-muted-foreground">
                  Base Currency: <strong>{c.base_currency}</strong> {c.base_currency_locked ? '(Locked)' : ''}
                </span>
              </div>
              <h2 className="mt-2 text-base font-bold">{c.legal_name_en}</h2>
              <p className="text-xs text-muted-foreground">{c.legal_name_km}</p>
              <p className="mt-2 text-xs">GDT VAT TIN: {c.vat_tin || 'Not set'}</p>
            </div>
          ))}
        </div>

        <div className="rounded-xl border border-border bg-card p-4">
          <h2 className="mb-3 text-sm font-bold">2026 Accounting Fiscal Periods (BR-020)</h2>
          <div className="grid gap-2 sm:grid-cols-3 md:grid-cols-4">
            {periods?.map((p) => (
              <div key={p.id} className="flex items-center justify-between rounded-lg border border-border p-3 text-xs">
                <div>
                  <div className="font-bold">{p.period_code}</div>
                  <div className="text-[10px] text-muted-foreground">{p.status}</div>
                </div>
                {p.status === 'OPEN' ? (
                  <button
                    onClick={() => closePeriod.mutate(p.id)}
                    className="flex items-center gap-1 rounded bg-amber-100 px-2 py-1 text-[11px] font-semibold text-amber-800 hover:bg-amber-200"
                  >
                    <Lock className="h-3 w-3" /> Close
                  </button>
                ) : p.status === 'SOFT_CLOSED' ? (
                  <button
                    onClick={() => reopenPeriod.mutate(p.id)}
                    className="flex items-center gap-1 rounded bg-emerald-100 px-2 py-1 text-[11px] font-semibold text-emerald-800 hover:bg-emerald-200"
                  >
                    <Unlock className="h-3 w-3" /> Reopen
                  </button>
                ) : (
                  <span className="text-[10px] text-red-600">LOCKED</span>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </ErpShell>
  );
}
