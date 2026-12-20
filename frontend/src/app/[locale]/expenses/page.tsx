'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Paperclip, Plus, Receipt } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, Modal, NativeSelect, PageHeader, StatusBadge } from '@/components/ui/primitives';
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

export default function ExpensesPage() {
  const t = useTranslations('pages.expenses');
  const tCommon = useTranslations('common');
  const locale = useLocale();
  const qc = useQueryClient();
  const [category, setCategory] = useState('Office Supplies');
  const [amount, setAmount] = useState('50.0000');
  const [accountId, setAccountId] = useState('');
  const [attClaimId, setAttClaimId] = useState('');
  const [attFileName, setAttFileName] = useState('receipt.pdf');
  const [claimModalOpen, setClaimModalOpen] = useState(false);
  const [attModalOpen, setAttModalOpen] = useState(false);
  const [err, setErr] = useState('');

  const { data: budgets } = useQuery({ queryKey: ['exp-budgets'], queryFn: () => apiFetch<BudgetRow[]>('/expenses/budgets') });
  const { data: claims } = useQuery({ queryKey: ['exp-claims'], queryFn: () => apiFetch<ClaimRow[]>('/expenses/claims') });
  const { data: attachments } = useQuery({
    queryKey: ['exp-attachments'],
    queryFn: () => apiFetch<Array<{ id: string; entity_id: string; file_name: string; mime_type: string; object_key: string }>>('/attachments?entity_type=EXPENSE_CLAIM'),
  });

  const addAttachment = useMutation({
    mutationFn: () =>
      apiFetch('/attachments', {
        method: 'POST',
        body: JSON.stringify({
          entity_type: 'EXPENSE_CLAIM',
          entity_id: attClaimId || claims?.[0]?.id,
          file_name: attFileName,
        }),
      }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['exp-attachments'] });
    },
    onError: (e: Error) => setErr(e.message),
  });
  const { data: accounts } = useQuery({
    queryKey: ['acc-coa-exp'],
    queryFn: () => apiFetch<Array<{ id: string; code: string; name_en: string; name_km: string; account_type: string }>>('/accounting/accounts'),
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

  const payClaim = useMutation({
    mutationFn: (id: string) => apiFetch(`/expenses/claims/${id}/pay`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['exp-claims'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const budgetCols: ColumnDef<BudgetRow>[] = [
    { accessorKey: 'name', header: t('budgetName') },
    { accessorKey: 'fiscal_year', header: t('year') },
    { accessorKey: 'enforcement_mode', header: t('mode') },
    { accessorKey: 'budget_amount_base', header: t('budgetAmt') },
    { accessorKey: 'actual_amount_base', header: t('actualAmt') },
  ];

  const claimCols: ColumnDef<ClaimRow>[] = [
    { accessorKey: 'doc_no', header: t('claimNo'), cell: ({ row }) => <span className="font-mono font-semibold">{row.original.doc_no}</span> },
    { accessorKey: 'claim_date', header: tCommon('date') },
    { accessorKey: 'category', header: t('category') },
    { accessorKey: 'total_base', header: tCommon('amount'), cell: ({ row }) => <span className="tabular">${Number(row.original.total_base).toFixed(2)}</span> },
    { accessorKey: 'status', header: tCommon('status'), cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'act',
      header: tCommon('actions'),
      cell: ({ row }) =>
        row.original.status === 'PENDING_APPROVAL' ? (
          <Button size="sm" variant="success" onClick={() => approveClaim.mutate(row.original.id)}>
            {t('approvePost')}
          </Button>
        ) : row.original.status === 'POSTED' ? (
          <Button size="sm" variant="secondary" onClick={() => payClaim.mutate(row.original.id)}>
            Pay Claim
          </Button>
        ) : null,
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={Receipt}
          title={t('title')}
          description={t('desc')}
          actions={
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" onClick={() => setAttModalOpen(true)} disabled={!claims?.length}>
                <Paperclip className="size-4" />
                Attach Receipt
              </Button>
              <Button onClick={() => setClaimModalOpen(true)}>
                <Plus className="size-4" />
                {t('submitClaim')}
              </Button>
            </div>
          }
        />

        {err && <Alert tone="danger">{err}</Alert>}

        <Modal open={claimModalOpen} onClose={() => setClaimModalOpen(false)} title={t('submitClaim')} size="md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              submitClaim.mutate(undefined, { onSuccess: () => setClaimModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">Expense GL Account</label>
              <NativeSelect value={accountId || expAccounts[0]?.id || ''} onChange={(e) => setAccountId(e.target.value)}>
                {expAccounts.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.code} — {locale === 'km' && a.name_km ? a.name_km : a.name_en}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{t('category')}</label>
                <Input value={category} onChange={(e) => setCategory(e.target.value)} placeholder={t('category')} required />
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{tCommon('amount')} (USD)</label>
                <Input type="number" step="any" value={amount} onChange={(e) => setAmount(e.target.value)} placeholder={tCommon('amount')} required />
              </div>
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setClaimModalOpen(false)}>
                {locale === 'km' ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={submitClaim.isPending}>
                {submitClaim.isPending ? 'Saving...' : t('submitClaim')}
              </Button>
            </div>
          </form>
        </Modal>

        <Modal open={attModalOpen} onClose={() => setAttModalOpen(false)} title="Attach Supporting Receipt" size="md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              addAttachment.mutate(undefined, { onSuccess: () => setAttModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">Expense Claim</label>
              <NativeSelect value={attClaimId || claims?.[0]?.id || ''} onChange={(e) => setAttClaimId(e.target.value)}>
                {(claims || []).map((c) => <option key={c.id} value={c.id}>{c.doc_no} — {c.category}</option>)}
              </NativeSelect>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">Receipt File Name</label>
              <Input value={attFileName} onChange={(e) => setAttFileName(e.target.value)} placeholder="Receipt File Name" required />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setAttModalOpen(false)}>
                {locale === 'km' ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={!claims?.length || addAttachment.isPending}>
                + Attach Receipt
              </Button>
            </div>
          </form>
        </Modal>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('claimsTitle')}</h2>
          <DataTable columns={claimCols} data={claims || []} />
        </div>
        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('budgetsTitle')}</h2>
          <DataTable columns={budgetCols} data={budgets || []} />
        </div>

        <Card>
          <CardHeader className="flex-row items-center justify-between space-y-0">
            <CardTitle>Supporting Receipt Attachments ({attachments?.length || 0})</CardTitle>
            <Button size="sm" variant="outline" disabled={!claims?.length} onClick={() => setAttModalOpen(true)}>
              <Paperclip className="size-3.5" /> + Attach Receipt
            </Button>
          </CardHeader>
          <CardContent>
            <div className="grid gap-2 sm:grid-cols-3 text-xs">
              {(attachments || []).slice(0, 9).map((a) => (
                <div key={a.id} className="flex items-center justify-between rounded border px-2.5 py-1.5">
                  <span className="truncate font-mono">{a.file_name}</span>
                  <Badge tone="info">{a.mime_type}</Badge>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>
    </ErpShell>
  );
}
