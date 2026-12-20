'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { BookOpen, ExternalLink, Plus, RefreshCw } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useMemo, useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, Modal, PageHeader, Select } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch } from '@/lib/api';

interface AccountRow {
  id: string;
  code: string;
  name_en: string;
  name_km: string;
  account_type: string;
  normal_balance: string;
  currency: string;
  is_control_account: boolean;
}

const ACCOUNT_TYPES = ['ALL', 'ASSET', 'LIABILITY', 'EQUITY', 'REVENUE', 'EXPENSE'] as const;

export default function ChartOfAccountsPage() {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [filterType, setFilterType] = useState<string>('ALL');
  const [showCreate, setShowCreate] = useState(false);

  const [code, setCode] = useState('');
  const [nameEn, setNameEn] = useState('');
  const [nameKm, setNameKm] = useState('');
  const [accType, setAccType] = useState('EXPENSE');
  const [normalBal, setNormalBal] = useState('DEBIT');
  const [currency, setCurrency] = useState('USD');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: accounts = [], isLoading, refetch } = useQuery({
    queryKey: ['acc-coa-full'],
    queryFn: () => apiFetch<AccountRow[]>('/accounting/accounts'),
  });

  const filtered = useMemo(
    () => (filterType === 'ALL' ? accounts : accounts.filter((a) => a.account_type === filterType)),
    [accounts, filterType]
  );

  const createAcct = useMutation({
    mutationFn: () =>
      apiFetch('/accounting/accounts', {
        method: 'POST',
        body: JSON.stringify({
          code,
          name_en: nameEn,
          name_km: nameKm,
          account_type: accType,
          normal_balance: normalBal,
          currency,
        }),
      }),
    onSuccess: () => {
      setErr('');
      setMsg(`GL Account ${code} (${nameEn}) created.`);
      setCode('');
      setNameEn('');
      setNameKm('');
      setShowCreate(false);
      qc.invalidateQueries({ queryKey: ['acc-coa-full'] });
      qc.invalidateQueries({ queryKey: ['acc-coa'] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const columns: ColumnDef<AccountRow>[] = [
    {
      accessorKey: 'code',
      header: isKm ? 'លេខគណនី' : 'Code',
      cell: ({ row }) => <span className="font-mono font-semibold">{row.original.code}</span>,
    },
    { accessorKey: 'name_en', header: isKm ? 'ឈ្មោះគណនី (EN)' : 'Account Name (EN)' },
    { accessorKey: 'name_km', header: isKm ? 'ឈ្មោះគណនី (KM)' : 'Account Name (KM)' },
    {
      accessorKey: 'account_type',
      header: isKm ? 'ប្រភេទ' : 'Type',
      cell: ({ row }) => <Badge tone="primary">{row.original.account_type}</Badge>,
    },
    { accessorKey: 'normal_balance', header: isKm ? 'សមតុល្យធម្មតា' : 'Normal' },
    { accessorKey: 'currency', header: 'Currency' },
    {
      id: 'act',
      header: 'Detail',
      cell: ({ row }) => (
        <Link
          href={`/accounting/accounts/${row.original.id}`}
          className="inline-flex h-7 items-center gap-1 rounded-md border bg-card px-2 text-xs font-medium hover:bg-accent"
        >
          <ExternalLink className="size-3" />
          Detail
        </Link>
      ),
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={BookOpen}
          title={isKm ? 'តារាងគណនី (Chart of Accounts — UI-GL-01)' : 'Chart of Accounts (UI-GL-01)'}
          description="CIFRS-aligned GL account hierarchy (1xxx Assets, 2xxx Liabilities, 3xxx Equity, 4xxx Revenue, 5xxx-6xxx Expenses)"
          actions={
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={() => refetch()}>
                <RefreshCw className="size-3.5" />
                Refresh
              </Button>
              <Button size="sm" onClick={() => setShowCreate((v) => !v)}>
                <Plus className="size-3.5" />
                {isKm ? 'បន្ថែមគណនីថ្មី' : 'New Account'}
              </Button>
            </div>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Modal open={showCreate} onClose={() => setShowCreate(false)} title="Create GL Account" size="lg">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createAcct.mutate();
            }}
            className="grid gap-3 md:grid-cols-3"
          >
              <div className="space-y-1">
                <label className="text-xs text-muted-foreground">Account Code *</label>
                <Input required value={code} onChange={(e) => setCode(e.target.value)} placeholder="6250" />
              </div>
              <div className="space-y-1">
                <label className="text-xs text-muted-foreground">Name (EN) *</label>
                <Input required value={nameEn} onChange={(e) => setNameEn(e.target.value)} placeholder="Marketing & Advertising" />
              </div>
              <div className="space-y-1">
                <label className="text-xs text-muted-foreground">Name (KM)</label>
                <Input value={nameKm} onChange={(e) => setNameKm(e.target.value)} placeholder="ចំណាយទីផ្សារ" />
              </div>
              <div className="space-y-1">
                <label className="text-xs text-muted-foreground">Account Type *</label>
                <Select
                  value={accType}
                  onChange={(v) => {
                    setAccType(v);
                    setNormalBal(v === 'ASSET' || v === 'EXPENSE' ? 'DEBIT' : 'CREDIT');
                  }}
                  searchable={false}
                  options={['ASSET', 'LIABILITY', 'EQUITY', 'REVENUE', 'EXPENSE'].map((t) => ({ value: t, label: t }))}
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs text-muted-foreground">Normal Balance</label>
                <Select
                  value={normalBal}
                  onChange={setNormalBal}
                  searchable={false}
                  options={[
                    { value: 'DEBIT', label: 'DEBIT' },
                    { value: 'CREDIT', label: 'CREDIT' },
                  ]}
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs text-muted-foreground">Currency</label>
                <Select
                  value={currency}
                  onChange={setCurrency}
                  searchable={false}
                  options={[
                    { value: 'USD', label: 'USD' },
                    { value: 'KHR', label: 'KHR' },
                  ]}
                />
              </div>
              <div className="flex items-center justify-end gap-2 border-t border-border pt-4 md:col-span-3">
                <Button type="button" variant="outline" onClick={() => setShowCreate(false)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={createAcct.isPending}>
                  Save Account
                </Button>
              </div>
            </form>
        </Modal>

        <div className="flex flex-wrap gap-1.5">
          {ACCOUNT_TYPES.map((t) => (
            <Button
              key={t}
              size="xs"
              variant={filterType === t ? 'default' : 'outline'}
              onClick={() => setFilterType(t)}
            >
              {t} ({t === 'ALL' ? accounts.length : accounts.filter((a) => a.account_type === t).length})
            </Button>
          ))}
        </div>

        {isLoading ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">Loading chart of accounts...</Card>
        ) : (
          <DataTable columns={columns} data={filtered} />
        )}
      </div>
    </ErpShell>
  );
}
