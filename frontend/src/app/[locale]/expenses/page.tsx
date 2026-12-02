'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { apiFetch } from '@/lib/api';

interface BudgetRow {
  id: string;
  name: string;
  fiscal_year: number;
  enforcement_mode: string;
  budget_amount_base: string;
  actual_amount_base: string;
}

interface ClaimRow {
  id: string;
  doc_no: string;
  claim_date: string;
  category: string;
  total_base: string;
  status: string;
}

const budgetCols: ColumnDef<BudgetRow>[] = [
  { accessorKey: 'name', header: 'Budget Name' },
  { accessorKey: 'fiscal_year', header: 'Year' },
  { accessorKey: 'enforcement_mode', header: 'Mode' },
  { accessorKey: 'budget_amount_base', header: 'Budget ($)' },
  { accessorKey: 'actual_amount_base', header: 'Actual ($)' },
];

export default function ExpensesPage() {
  const qc = useQueryClient();
  const [category, setCategory] = useState('Office Supplies');
  const [amount, setAmount] = useState('50.0000');
  const [accountId, setAccountId] = useState('');
  const [err, setErr] = useState('');

  const { data: budgets } = useQuery({ queryKey: ['exp-budgets'], queryFn: () => apiFetch<BudgetRow[]>('/expenses/budgets') });
  const { data: claims } = useQuery({ queryKey: ['exp-claims'], queryFn: () => apiFetch<ClaimRow[]>('/expenses/claims') });
  const { data: accounts } = useQuery({
    queryKey: ['acc-coa-exp'],
    queryFn: () => apiFetch<Array<{ id: string; code: string; name_en: string; account_type: string }>>('/accounting/accounts'),
  });

  const expAccounts = accounts?.filter((a) => a.account_type === 'EXPENSE') || [];

  const submitClaim = useMutation({
    mutationFn: () =>
      apiFetch('/expenses/claims', {
        method: 'POST',
        body: JSON.stringify({
          expense_account_id: accountId || expAccounts[0]?.id,
          claim_date: new Date().toISOString().slice(0, 10),
          category,
          amount_txn: amount,
          tax_txn: '0.0000',
        }),
      }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['exp-claims'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const approveClaim = useMutation({
    mutationFn: (id: string) => apiFetch(`/expenses/claims/${id}/approve`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['exp-claims'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const claimCols: ColumnDef<ClaimRow>[] = [
    { accessorKey: 'doc_no', header: 'Claim No' },
    { accessorKey: 'claim_date', header: 'Date' },
    { accessorKey: 'category', header: 'Category' },
    { accessorKey: 'total_base', header: 'Total ($)' },
    { accessorKey: 'status', header: 'Status' },
    {
      id: 'act',
      header: 'Action',
      cell: ({ row }) =>
        row.original.status === 'PENDING_APPROVAL' ? (
          <button
            onClick={() => approveClaim.mutate(row.original.id)}
            className="rounded bg-emerald-600 px-2 py-1 text-[11px] font-semibold text-white"
          >
            Approve & Post
          </button>
        ) : null,
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-bold">Expenses & Department Budgets (M20)</h1>
          <p className="text-xs text-muted-foreground">STRICT / WARN Budget Enforcement, Claims & GL Posting</p>
        </div>

        {err && <div className="rounded border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-700">{err}</div>}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            submitClaim.mutate();
          }}
          className="grid gap-3 rounded-xl border border-border bg-card p-4 sm:grid-cols-4"
        >
          <select value={accountId || expAccounts[0]?.id || ''} onChange={(e) => setAccountId(e.target.value)} className="rounded border border-border bg-background px-2 py-1.5 text-xs">
            {expAccounts.map((a) => (
              <option key={a.id} value={a.id}>{a.code} — {a.name_en}</option>
            ))}
          </select>
          <input value={category} onChange={(e) => setCategory(e.target.value)} placeholder="Category" className="rounded border border-border bg-background px-2 py-1.5 text-xs" />
          <input value={amount} onChange={(e) => setAmount(e.target.value)} placeholder="Amount ($)" className="rounded border border-border bg-background px-2 py-1.5 text-xs" />
          <button type="submit" className="rounded bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground">
            + Submit Expense Claim
          </button>
        </form>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">Expense Claims</h2>
          <DataTable columns={claimCols} data={claims || []} />
        </div>
        <div className="space-y-2">
          <h2 className="text-sm font-semibold">Department & Project Budgets</h2>
          <DataTable columns={budgetCols} data={budgets || []} />
        </div>
      </div>
    </ErpShell>
  );
}
