'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Landmark } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, CardContent, CardHeader, CardTitle, Input, NativeSelect, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface CashAcct {
  id: string;
  code: string;
  name_en: string;
  name_km: string;
  account_kind: string;
  currency: string;
}

interface CashClose {
  id: string;
  closing_date: string;
  expected_balance_base: string;
  counted_balance_base: string;
  variance_base: string;
  status: string;
}

export default function CashPage() {
  const t = useTranslations('pages.cash');
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const { data: accounts } = useQuery({ queryKey: ['cash-accts'], queryFn: () => apiFetch<CashAcct[]>('/cash/accounts') });
  const { data: closings } = useQuery({ queryKey: ['cash-closings'], queryFn: () => apiFetch<CashClose[]>('/cash/closings') });

  const [closeBankId, setCloseBankId] = useState('');
  const [expectedAmt, setExpectedAmt] = useState('500.0000');
  const [countedAmt, setCountedAmt] = useState('500.0000');
  const [fromBankId, setFromBankId] = useState('');
  const [toBankId, setToBankId] = useState('');
  const [transferAmt, setTransferAmt] = useState('100.0000');
  const [reconBankId, setReconBankId] = useState('');
  const [stmtBal, setStmtBal] = useState('1000.0000');
  const [lastReconId, setLastReconId] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const reconcileBank = useMutation({
    mutationFn: () =>
      apiFetch<{ id: string; book_balance: string; statement_ending_balance: string }>('/accounting/bank-reconciliations', {
        method: 'POST',
        body: JSON.stringify({
          bank_account_id: reconBankId || accounts?.[0]?.id,
          statement_date: new Date().toISOString().slice(0, 10),
          statement_ending_balance: stmtBal,
        }),
      }),
    onSuccess: (d) => {
      setErr('');
      setLastReconId(d.id);
      setMsg(`Draft bank reconciliation saved (Book $${d.book_balance} vs Stmt $${d.statement_ending_balance}).`);
    },
    onError: (e: Error) => setErr(e.message),
  });

  const finalizeRecon = useMutation({
    mutationFn: (id: string) => apiFetch(`/accounting/bank-reconciliations/${id}/finalize`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      setLastReconId('');
      setMsg('Bank reconciliation FINALIZED.');
    },
    onError: (e: Error) => setErr(e.message),
  });

  const createClosing = useMutation({
    mutationFn: () =>
      apiFetch<{ variance_base: string }>('/cash/closings', {
        method: 'POST',
        body: JSON.stringify({
          bank_account_id: closeBankId || accounts?.[0]?.id,
          closing_date: new Date().toISOString().slice(0, 10),
          expected_balance_base: expectedAmt,
          counted_balance_base: countedAmt,
        }),
      }),
    onSuccess: (d) => {
      setErr('');
      setMsg(`Cash closing posted (Variance: $${d.variance_base})`);
      qc.invalidateQueries({ queryKey: ['cash-closings'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const createTransfer = useMutation({
    mutationFn: () =>
      apiFetch<{ je_no: string }>('/cash/transfers', {
        method: 'POST',
        body: JSON.stringify({
          from_bank_account_id: fromBankId || accounts?.[0]?.id,
          to_bank_account_id: toBankId || accounts?.[1]?.id || accounts?.[0]?.id,
          transfer_date: new Date().toISOString().slice(0, 10),
          amount_base: transferAmt,
        }),
      }),
    onSuccess: (d) => {
      setErr('');
      setMsg(`Inter-bank transfer posted (${d.je_no})`);
    },
    onError: (e: Error) => setErr(e.message),
  });

  const acctCols: ColumnDef<CashAcct>[] = [
    { accessorKey: 'code', header: isKm ? 'កូដ' : 'Code' },
    { accessorKey: 'name_en', header: isKm ? 'ឈ្មោះគណនី' : 'Account Name' },
    { accessorKey: 'account_kind', header: isKm ? 'ប្រភេទ' : 'Kind' },
    { accessorKey: 'currency', header: isKm ? 'រូបិយប័ណ្ណ' : 'Currency' },
  ];

  const closeCols: ColumnDef<CashClose>[] = [
    { accessorKey: 'closing_date', header: isKm ? 'កាលបរិច្ឆេទ' : 'Date' },
    { accessorKey: 'expected_balance_base', header: isKm ? 'រំពឹងទុក ($)' : 'Expected ($)' },
    { accessorKey: 'counted_balance_base', header: isKm ? 'រាប់ជាក់ស្តែង ($)' : 'Counted ($)' },
    { accessorKey: 'variance_base', header: isKm ? 'គម្លាត ($)' : 'Variance ($)' },
    { accessorKey: 'status', header: isKm ? 'ស្ថានភាព' : 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader icon={Landmark} title={t('title')} description={t('desc')} />
        {err && <Alert tone="danger">{err}</Alert>}
        {msg && <Alert tone="success">{msg}</Alert>}

        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="p-4 space-y-3">
            <h3 className="text-sm font-semibold khmer-safe">{isKm ? 'ការបិទសាច់ប្រាក់ប្រចាំថ្ងៃ (PR-08)' : 'Daily Cash Closing (PR-08 Over/Short)'}</h3>
            <div className="grid gap-2 sm:grid-cols-4">
              <NativeSelect value={closeBankId || accounts?.[0]?.id || ''} onChange={(e) => setCloseBankId(e.target.value)}>
                {accounts?.map((a) => <option key={a.id} value={a.id}>{a.code}</option>)}
              </NativeSelect>
              <Input value={expectedAmt} onChange={(e) => setExpectedAmt(e.target.value)} placeholder={isKm ? 'រំពឹងទុក ($)' : 'Expected ($)'} />
              <Input value={countedAmt} onChange={(e) => setCountedAmt(e.target.value)} placeholder={isKm ? 'រាប់ជាក់ស្តែង ($)' : 'Counted ($)'} />
              <Button onClick={() => createClosing.mutate()} disabled={!accounts?.length || createClosing.isPending}>{isKm ? 'បិទទូសាច់ប្រាក់' : 'Close Safe'}</Button>
            </div>
          </Card>

          <Card className="p-4 space-y-3">
            <h3 className="text-sm font-semibold khmer-safe">{isKm ? 'ការផ្ទេរប្រាក់រវាងគណនីធនាគារ' : 'Inter-Account Transfer'}</h3>
            <div className="grid gap-2 sm:grid-cols-4">
              <NativeSelect value={fromBankId || accounts?.[0]?.id || ''} onChange={(e) => setFromBankId(e.target.value)}>
                {accounts?.map((a) => <option key={a.id} value={a.id}>{isKm ? `ពី៖ ${a.code}` : `From: ${a.code}`}</option>)}
              </NativeSelect>
              <NativeSelect value={toBankId || accounts?.[1]?.id || accounts?.[0]?.id || ''} onChange={(e) => setToBankId(e.target.value)}>
                {accounts?.map((a) => <option key={a.id} value={a.id}>{isKm ? `ទៅ៖ ${a.code}` : `To: ${a.code}`}</option>)}
              </NativeSelect>
              <Input value={transferAmt} onChange={(e) => setTransferAmt(e.target.value)} placeholder={isKm ? 'ទឹកប្រាក់ ($)' : 'Amount ($)'} />
              <Button variant="outline" onClick={() => createTransfer.mutate()} disabled={(accounts?.length || 0) < 2 || createTransfer.isPending}>{isKm ? 'ផ្ទេរប្រាក់' : 'Transfer'}</Button>
            </div>
          </Card>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader><CardTitle className="khmer-safe">{isKm ? 'គណនីធនាគារ និងសាច់ប្រាក់' : 'Bank & Cash Accounts'}</CardTitle></CardHeader>
            <CardContent><DataTable data={accounts || []} columns={acctCols} searchPlaceholder={isKm ? 'ស្វែងរកគណនី...' : 'Search accounts...'} /></CardContent>
          </Card>
          <Card>
            <CardHeader><CardTitle className="khmer-safe">{isKm ? 'កំណត់ត្រាបិទសាច់ប្រាក់' : 'Cash Closings'}</CardTitle></CardHeader>
            <CardContent><DataTable data={closings || []} columns={closeCols} searchPlaceholder={isKm ? 'ស្វែងរកការបិទបញ្ជី...' : 'Search closings...'} /></CardContent>
          </Card>
        </div>

        <Card className="p-4 space-y-3">
          <h3 className="text-sm font-semibold khmer-safe">{isKm ? 'ផ្ទៀងផ្ទាត់របាយការណ៍ធនាគារ (M16)' : 'Bank Statement Reconciliation (M16)'}</h3>
          <div className="flex flex-wrap items-center gap-2">
            <NativeSelect value={reconBankId || accounts?.[0]?.id || ''} onChange={(e) => setReconBankId(e.target.value)} className="w-56">
              {accounts?.map((a) => <option key={a.id} value={a.id}>{a.code} — {isKm && a.name_km ? a.name_km : a.name_en}</option>)}
            </NativeSelect>
            <Input value={stmtBal} onChange={(e) => setStmtBal(e.target.value)} placeholder={isKm ? 'សមតុល្យចុងគ្រាធនាគារ ($)' : 'Statement Ending Balance ($)'} className="w-48" />
            <Button variant="secondary" onClick={() => reconcileBank.mutate()} disabled={!accounts?.length || reconcileBank.isPending}>
              {isKm ? 'ផ្ទៀងផ្ទាត់ធនាគារ' : 'Reconcile Statement'}
            </Button>
            {lastReconId && (
              <Button variant="success" onClick={() => finalizeRecon.mutate(lastReconId)} disabled={finalizeRecon.isPending}>
                {isKm ? 'បញ្ចប់ការផ្ទៀងផ្ទាត់' : 'Finalize Draft Recon'}
              </Button>
            )}
          </div>
        </Card>
      </div>
    </ErpShell>
  );
}
