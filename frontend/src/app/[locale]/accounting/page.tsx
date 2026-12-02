'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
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

const coaCols: ColumnDef<CoaRow>[] = [
  { accessorKey: 'code', header: 'Code' },
  { accessorKey: 'name_en', header: 'Account (EN)' },
  { accessorKey: 'name_km', header: 'Account (KM)' },
  { accessorKey: 'account_type', header: 'Type' },
  { accessorKey: 'normal_balance', header: 'Normal' },
];

const jeCols: ColumnDef<JeRow>[] = [
  { accessorKey: 'je_no', header: 'JE No' },
  { accessorKey: 'posting_date', header: 'Date' },
  { accessorKey: 'source_type', header: 'Source' },
  { accessorKey: 'description', header: 'Description' },
  { accessorKey: 'total_debit_base', header: 'Debit ($)' },
  { accessorKey: 'total_credit_base', header: 'Credit ($)' },
  { accessorKey: 'status', header: 'Status' },
];

export default function AccountingPage() {
  const qc = useQueryClient();
  const [drAcct, setDrAcct] = useState('6210');
  const [crAcct, setCrAcct] = useState('1120');
  const [amount, setAmount] = useState('100.0000');
  const [desc, setDesc] = useState('');
  const [err, setErr] = useState('');

  const { data: coa } = useQuery({ queryKey: ['acc-coa'], queryFn: () => apiFetch<CoaRow[]>('/accounting/accounts') });
  const { data: journals } = useQuery({ queryKey: ['acc-je'], queryFn: () => apiFetch<JeRow[]>('/accounting/journals') });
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

  return (
    <ErpShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold">Accounting & General Ledger (M13–M16)</h1>
            <p className="text-xs text-muted-foreground">CIFRS Chart of Accounts, Balanced Journals, Trial Balance & Financial Statements</p>
          </div>
          {tb && (
            <div className="rounded-lg border border-border bg-card px-4 py-2 text-xs">
              Trial Balance: <strong>Dr ${tb.total_debit}</strong> = <strong>Cr ${tb.total_credit}</strong>{' '}
              <span className={tb.balanced ? 'text-emerald-600 font-bold' : 'text-red-600 font-bold'}>
                ({tb.balanced ? 'BALANCED' : 'UNBALANCED'})
              </span>
            </div>
          )}
        </div>

        {err && <div className="rounded border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-700">{err}</div>}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            postJe.mutate();
          }}
          className="grid gap-3 rounded-xl border border-border bg-card p-4 sm:grid-cols-5"
        >
          <input value={drAcct} onChange={(e) => setDrAcct(e.target.value)} placeholder="Debit Account Code" className="rounded border border-border bg-background px-2.5 py-1.5 text-xs" />
          <input value={crAcct} onChange={(e) => setCrAcct(e.target.value)} placeholder="Credit Account Code" className="rounded border border-border bg-background px-2.5 py-1.5 text-xs" />
          <input value={amount} onChange={(e) => setAmount(e.target.value)} placeholder="Amount ($)" className="rounded border border-border bg-background px-2.5 py-1.5 text-xs" />
          <input value={desc} onChange={(e) => setDesc(e.target.value)} placeholder="Description" className="rounded border border-border bg-background px-2.5 py-1.5 text-xs" />
          <button type="submit" className="rounded bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground">
            Post Balanced JE
          </button>
        </form>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">Posted Journal Entries</h2>
          <DataTable columns={jeCols} data={journals || []} />
        </div>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">Chart of Accounts (CIFRS for SMEs)</h2>
          <DataTable columns={coaCols} data={coa || []} />
        </div>
      </div>
    </ErpShell>
  );
}
