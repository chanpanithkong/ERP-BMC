'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Landmark, Link2, RefreshCw, UploadCloud } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, NativeSelect, PageHeader, StatCard, StatusBadge } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch } from '@/lib/api';

interface BankAccount {
  id: string;
  code: string;
  name_en: string;
  bank_name: string | null;
  currency: string;
}

interface BankConnection {
  id: string;
  bank_account_id: string;
  provider: string;
  account_number_mask: string;
  sync_mode: string;
  status: string;
  last_synced_at: string | null;
  last_cursor: string | null;
}

interface ReconciliationRow {
  id: string;
  bank_account_id: string;
  statement_date: string;
  statement_ending_balance: string;
  status: string;
}

interface StatementLineRow {
  id: string;
  txn_date: string;
  description: string;
  reference: string | null;
  amount: string;
  is_matched: boolean;
}

export default function CashReconciliationPage() {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();

  const [acctId, setAcctId] = useState('');
  const [provider, setProvider] = useState('ABA_OPEN_API');
  const [mask, setMask] = useState('****8821');
  const [syncMode, setSyncMode] = useState('SANDBOX');
  const [selectedRecId, setSelectedRecId] = useState<string>('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: accounts } = useQuery({
    queryKey: ['cash-accounts'],
    queryFn: () => apiFetch<BankAccount[]>('/cash/accounts'),
  });
  const { data: connections } = useQuery({
    queryKey: ['open-banking-conns'],
    queryFn: () => apiFetch<BankConnection[]>('/cash/open-banking/connections'),
  });
  const { data: recs } = useQuery({
    queryKey: ['cash-recs'],
    queryFn: () => apiFetch<ReconciliationRow[]>('/cash/reconciliations'),
  });

  const activeRecId = selectedRecId || recs?.[0]?.id || '';
  const { data: stmtLines } = useQuery({
    queryKey: ['rec-lines', activeRecId],
    queryFn: () => apiFetch<StatementLineRow[]>(`/cash/open-banking/reconciliations/${activeRecId}/lines`),
    enabled: Boolean(activeRecId),
  });

  const connectFeed = useMutation({
    mutationFn: () =>
      apiFetch<BankConnection>('/cash/open-banking/connections', {
        method: 'POST',
        body: JSON.stringify({
          bank_account_id: acctId || accounts?.[0]?.id,
          provider,
          account_number_mask: mask,
          sync_mode: syncMode,
        }),
      }),
    onSuccess: () => {
      setErr('');
      setMsg(isKm ? 'បានភ្ជាប់គណនីធនាគារ Open-Banking ដោយជោគជ័យ' : 'Connected bank feed successfully.');
      qc.invalidateQueries({ queryKey: ['open-banking-conns'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const syncFeed = useMutation({
    mutationFn: (connId: string) =>
      apiFetch<{ reconciliation_id: string; imported_lines: number; auto_matched_lines: number }>(
        `/cash/open-banking/connections/${connId}/sync`,
        { method: 'POST' }
      ),
    onSuccess: (res) => {
      setErr('');
      setSelectedRecId(res.reconciliation_id);
      setMsg(
        isKm
          ? `បានទាញរបាយការណ៍ធនាគារ ${res.imported_lines} ប្រតិបត្តិការ (ផ្ទៀងផ្ទាត់ស្វ័យប្រវត្តិ ${res.auto_matched_lines})`
          : `Synced ${res.imported_lines} live statement lines — ${res.auto_matched_lines} auto-matched to posted GL entries.`
      );
      qc.invalidateQueries({ queryKey: ['open-banking-conns'] });
      qc.invalidateQueries({ queryKey: ['cash-recs'] });
      qc.invalidateQueries({ queryKey: ['rec-lines'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const uploadCamt053 = useMutation({
    mutationFn: async (file: File) => {
      const targetAcct = acctId || accounts?.[0]?.id;
      const fd = new FormData();
      fd.append('file', file);
      return apiFetch<{ reconciliation_id: string; imported_lines: number; auto_matched_lines: number }>(
        `/cash/open-banking/import-camt053/${targetAcct}`,
        { method: 'POST', body: fd }
      );
    },
    onSuccess: (res) => {
      setErr('');
      setSelectedRecId(res.reconciliation_id);
      setMsg(`ISO-20022 camt.053 imported: ${res.imported_lines} lines (${res.auto_matched_lines} matched).`);
      qc.invalidateQueries({ queryKey: ['cash-recs'] });
      qc.invalidateQueries({ queryKey: ['rec-lines'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const recCols: ColumnDef<ReconciliationRow>[] = [
    { accessorKey: 'statement_date', header: isKm ? 'កាលបរិច្ឆេទ' : 'Statement Date' },
    { accessorKey: 'statement_ending_balance', header: isKm ? 'សមតុល្យ ($)' : 'Statement Bal ($)', cell: ({ row }) => <span className="font-mono">${Number(row.original.statement_ending_balance).toLocaleString()}</span> },
    { accessorKey: 'status', header: isKm ? 'ស្ថានភាព' : 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'actions',
      header: isKm ? 'សកម្មភាព' : 'Actions',
      cell: ({ row }) => (
        <div className="flex gap-1.5">
          <Button size="xs" variant="outline" onClick={() => setSelectedRecId(row.original.id)}>
            {isKm ? 'មើលប្រតិបត្តិការ' : 'Lines'}
          </Button>
          <Link href={`/cash/reconciliation/${row.original.id}`} className="inline-flex h-7 items-center rounded-md border px-2 text-xs hover:bg-accent">
            {isKm ? 'លម្អិត' : 'Detail'}
          </Link>
        </div>
      ),
    },
  ];

  const matchedCount = (stmtLines || []).filter((l) => l.is_matched).length;

  return (
    <ErpShell>
      <div className="space-y-5">
        <PageHeader
          icon={Landmark}
          title={isKm ? 'ការធ្វើសមកាលកម្មធនាគារផ្ទាល់ និងការផ្ទៀងផ្ទាត់ (Open Banking)' : 'Live Open-Banking Statement Sync & Reconciliation'}
          description={isKm ? 'ភ្ជាប់ ABA / ACLEDA / Bakong KHQR / ISO-20022 និងផ្ទៀងផ្ទាត់ស្វ័យប្រវត្តិជាមួយ GL' : 'Connect ABA, ACLEDA, Bakong KHQR, or ISO-20022 camt.053 feeds and auto-match against posted GL journals'}
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <div className="grid gap-4 sm:grid-cols-4">
          <StatCard label={isKm ? 'គណនីធនាគារ' : 'Bank Accounts'} value={accounts?.length || 0} />
          <StatCard label={isKm ? 'តំណ Open-Banking' : 'Open-Banking Feeds'} value={connections?.length || 0} tone="info" />
          <StatCard label={isKm ? 'ប្រតិបត្តិការសរុប' : 'Loaded Statement Lines'} value={stmtLines?.length || 0} tone="gold" />
          <StatCard label={isKm ? 'ផ្ទៀងផ្ទាត់ស្វ័យប្រវត្តិ' : 'Auto-Matched Lines'} value={matchedCount} tone="success" />
        </div>

        <Card className="p-4 space-y-3">
          <h2 className="text-sm font-semibold khmer-safe">{isKm ? 'ភ្ជាប់ប្រភពទិន្នន័យធនាគារ Open-Banking' : 'Connect Open-Banking Statement Feed'}</h2>
          <div className="grid gap-2 sm:grid-cols-5">
            <NativeSelect value={acctId || accounts?.[0]?.id || ''} onChange={(e) => setAcctId(e.target.value)}>
              {(accounts || []).map((a) => (
                <option key={a.id} value={a.id}>
                  {a.code} — {a.name_en} ({a.currency})
                </option>
              ))}
            </NativeSelect>
            <NativeSelect value={provider} onChange={(e) => setProvider(e.target.value)}>
              <option value="ABA_OPEN_API">ABA Bank Open API</option>
              <option value="ACLEDA_API">ACLEDA Open API</option>
              <option value="NBC_BAKONG">NBC Bakong KHQR</option>
              <option value="PLAID">Plaid Open Banking</option>
              <option value="ISO20022_WEBHOOK">ISO-20022 Webhook</option>
            </NativeSelect>
            <Input value={mask} onChange={(e) => setMask(e.target.value)} placeholder="Account Mask (e.g. ****8821)" />
            <NativeSelect value={syncMode} onChange={(e) => setSyncMode(e.target.value)}>
              <option value="SANDBOX">Sandbox Live Feed</option>
              <option value="LIVE_API">Live Bank API</option>
              <option value="WEBHOOK">Webhook / camt.053</option>
            </NativeSelect>
            <Button disabled={!(acctId || accounts?.[0]?.id) || connectFeed.isPending} onClick={() => connectFeed.mutate()}>
              <Link2 className="size-3.5" /> {isKm ? '+ ភ្ជាប់ធនាគារ' : '+ Connect Feed'}
            </Button>
          </div>
          <div className="flex flex-wrap items-center gap-3 pt-1">
            <label className="inline-flex h-8 cursor-pointer items-center gap-1.5 rounded-md border bg-card px-3 text-xs font-medium hover:bg-accent">
              <UploadCloud className="size-3.5" />
              {isKm ? 'នាំចូល XML ISO-20022 (camt.053)' : 'Import ISO-20022 camt.053 XML'}
              <input
                type="file"
                accept=".xml"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) uploadCamt053.mutate(f);
                  e.target.value = '';
                }}
              />
            </label>
          </div>
        </Card>

        {connections && connections.length > 0 && (
          <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
            {connections.map((c) => (
              <Card key={c.id} className="p-3.5 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <p className="text-xs font-semibold">{c.provider}</p>
                    <p className="font-mono text-[11px] text-muted-foreground">{c.account_number_mask} · {c.sync_mode}</p>
                  </div>
                  <StatusBadge status={c.status} />
                </div>
                <div className="flex items-center justify-between gap-2 pt-1 text-[11px] text-muted-foreground">
                  <span className="truncate">{c.last_synced_at ? `Synced ${c.last_synced_at.slice(0, 16)}` : 'Never synced'}</span>
                  <Button size="xs" onClick={() => syncFeed.mutate(c.id)} disabled={syncFeed.isPending}>
                    <RefreshCw className="size-3" /> {isKm ? 'សមកាលកម្មឥឡូវ' : 'Sync Live Feed'}
                  </Button>
                </div>
              </Card>
            ))}
          </div>
        )}

        {stmtLines && stmtLines.length > 0 && (
          <Card>
            <CardHeader><CardTitle className="khmer-safe">{isKm ? 'ប្រតិបត្តិការធនាគារដែលទាញចូល' : 'Synced Bank Statement Lines & Auto-Match'}</CardTitle></CardHeader>
            <CardContent>
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b bg-muted/40">
                      <th className="p-2 text-left">{isKm ? 'កាលបរិច្ឆេទ' : 'Date'}</th>
                      <th className="p-2 text-left">{isKm ? 'ការពិពណ៌នា' : 'Description'}</th>
                      <th className="p-2 text-left">{isKm ? 'លេខយោង' : 'Reference'}</th>
                      <th className="p-2 text-right">{isKm ? 'ទឹកប្រាក់' : 'Amount'}</th>
                      <th className="p-2 text-right">{isKm ? 'ស្ថានភាព GL' : 'GL Match'}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {stmtLines.map((l) => (
                      <tr key={l.id} className="border-b last:border-0">
                        <td className="p-2 font-mono">{l.txn_date}</td>
                        <td className="p-2">{l.description}</td>
                        <td className="p-2 font-mono text-muted-foreground">{l.reference || '—'}</td>
                        <td className="p-2 text-right font-mono">${Number(l.amount).toLocaleString()}</td>
                        <td className="p-2 text-right">
                          <Badge tone={l.is_matched ? 'success' : 'warning'}>{l.is_matched ? 'MATCHED' : 'UNMATCHED'}</Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>
        )}

        <Card>
          <CardHeader><CardTitle className="khmer-safe">{isKm ? 'បញ្ជីការផ្ទៀងផ្ទាត់ធនាគារ' : 'Bank Reconciliations'}</CardTitle></CardHeader>
          <CardContent><DataTable columns={recCols} data={recs || []} /></CardContent>
        </Card>
      </div>
    </ErpShell>
  );
}
