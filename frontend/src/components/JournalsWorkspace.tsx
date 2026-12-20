'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { BookText, ExternalLink, Plus, RefreshCw, RotateCcw, Trash2 } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useMemo, useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, Modal, PageHeader, Select, StatusBadge } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch } from '@/lib/api';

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

interface CoaOption {
  code: string;
  name_en: string;
  account_type: string;
}

interface JeLineDraft {
  account_code: string;
  debit_base: string;
  credit_base: string;
  description: string;
}

export function JournalsWorkspace({ initialCreateOpen = false }: { initialCreateOpen?: boolean }) {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [showCreate, setShowCreate] = useState(initialCreateOpen);
  const [postingDate, setPostingDate] = useState(new Date().toISOString().slice(0, 10));
  const [description, setDescription] = useState('');
  const [lines, setLines] = useState<JeLineDraft[]>([
    { account_code: '6210', debit_base: '100.00', credit_base: '0', description: 'Debit line' },
    { account_code: '1120', debit_base: '0', credit_base: '100.00', description: 'Credit line' },
  ]);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: journals = [], isLoading, refetch } = useQuery({
    queryKey: ['acc-journals-all'],
    queryFn: () => apiFetch<JeRow[]>('/accounting/journals'),
  });

  const { data: accounts = [] } = useQuery({
    queryKey: ['acc-coa-list'],
    queryFn: () => apiFetch<CoaOption[]>('/accounting/accounts'),
  });

  const totals = useMemo(() => {
    const dr = lines.reduce((acc, l) => acc + Number(l.debit_base || 0), 0);
    const cr = lines.reduce((acc, l) => acc + Number(l.credit_base || 0), 0);
    return { dr, cr, balanced: Math.abs(dr - cr) < 0.0001 && dr > 0 };
  }, [lines]);

  const postJe = useMutation({
    mutationFn: () =>
      apiFetch<{ je_no: string }>('/accounting/journals/post', {
        method: 'POST',
        body: JSON.stringify({
          posting_date: postingDate,
          description: description || 'Manual Multi-Line Journal Entry',
          currency: 'USD',
          fx_rate_to_base: '1.00000000',
          lines: lines.map((l) => ({
            account_code: l.account_code,
            debit_base: l.debit_base || '0',
            credit_base: l.credit_base || '0',
            description: l.description || description,
          })),
        }),
      }),
    onSuccess: (res) => {
      setErr('');
      setMsg(`Posted balanced Journal Entry ${res.je_no}.`);
      setDescription('');
      setShowCreate(false);
      qc.invalidateQueries({ queryKey: ['acc-journals-all'] });
      qc.invalidateQueries({ queryKey: ['acc-je'] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const reverseJe = useMutation({
    mutationFn: (id: string) =>
      apiFetch<{ je_no: string }>(`/accounting/journals/${id}/reverse`, {
        method: 'POST',
        body: JSON.stringify({
          reversal_date: new Date().toISOString().slice(0, 10),
          reason: 'Reversal from Journals screen',
        }),
      }),
    onSuccess: (res) => {
      setErr('');
      setMsg(`Reversal journal ${res.je_no} posted.`);
      qc.invalidateQueries({ queryKey: ['acc-journals-all'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const columns: ColumnDef<JeRow>[] = [
    {
      accessorKey: 'je_no',
      header: 'JE No',
      cell: ({ row }) => <span className="font-mono font-semibold">{row.original.je_no}</span>,
    },
    { accessorKey: 'posting_date', header: isKm ? 'កាលបរិច្ឆេទ' : 'Posting Date' },
    { accessorKey: 'source_type', header: isKm ? 'ប្រភព' : 'Source' },
    { accessorKey: 'description', header: isKm ? 'បរិយាយ' : 'Description' },
    {
      accessorKey: 'total_debit_base',
      header: isKm ? 'ឥណពន្ធ (Dr)' : 'Debit',
      cell: ({ row }) => <span className="tabular">${Number(row.original.total_debit_base).toFixed(2)}</span>,
    },
    {
      accessorKey: 'total_credit_base',
      header: isKm ? 'ឥណទាន (Cr)' : 'Credit',
      cell: ({ row }) => <span className="tabular">${Number(row.original.total_credit_base).toFixed(2)}</span>,
    },
    {
      accessorKey: 'status',
      header: isKm ? 'ស្ថានភាព' : 'Status',
      cell: ({ row }) => <StatusBadge status={row.original.status} />,
    },
    {
      id: 'act',
      header: isKm ? 'សកម្មភាព' : 'Actions',
      cell: ({ row }) => (
        <div className="flex gap-1.5">
          <Link
            href={`/accounting/journals/${row.original.id}`}
            className="inline-flex h-7 items-center gap-1 rounded-md border bg-card px-2 text-xs font-medium hover:bg-accent"
          >
            <ExternalLink className="size-3" />
            Detail
          </Link>
          {row.original.status === 'POSTED' && (
            <Button size="xs" variant="destructive" onClick={() => reverseJe.mutate(row.original.id)}>
              <RotateCcw className="size-3" />
              Reverse
            </Button>
          )}
        </div>
      ),
    },
  ];

  const updateLine = (idx: number, patch: Partial<JeLineDraft>) => {
    setLines((prev) => prev.map((ln, i) => (i === idx ? { ...ln, ...patch } : ln)));
  };

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={BookText}
          title={isKm ? 'ទិនានុប្បវត្តិគណនេយ្យ (UI-GL-02)' : 'Journal Entries (UI-GL-02)'}
          description={isKm ? 'កត់ត្រាទិនានុប្បវត្តិពហុបន្ទាត់ដែលមានតុល្យភាព Dr = Cr' : 'Multi-line double-entry journal posting & immutable reversals (BR-ACC-01)'}
          actions={
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={() => refetch()}>
                <RefreshCw className="size-3.5" />
                Refresh
              </Button>
              <Button size="sm" onClick={() => setShowCreate((v) => !v)}>
                <Plus className="size-3.5" />
                {isKm ? 'បង្កើត JE ថ្មី' : 'New Journal Entry'}
              </Button>
            </div>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Modal
          open={showCreate}
          onClose={() => setShowCreate(false)}
          title={isKm ? 'បញ្ចូលទិនានុប្បវត្តិពហុបន្ទាត់' : 'Post Multi-Line Journal Entry'}
          size="xl"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              postJe.mutate();
            }}
            className="space-y-4"
          >
            {err && <Alert tone="danger">{err}</Alert>}
              <div className="grid gap-3 md:grid-cols-3">
                <div className="space-y-1">
                  <label className="text-xs font-medium text-muted-foreground">Posting Date *</label>
                  <Input required type="date" value={postingDate} onChange={(e) => setPostingDate(e.target.value)} />
                </div>
                <div className="space-y-1 md:col-span-2">
                  <label className="text-xs font-medium text-muted-foreground">Journal Description *</label>
                  <Input required value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Monthly accrual / reclassification" />
                </div>
              </div>

              <div className="space-y-2 rounded-lg border p-3">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Debit / Credit Lines</span>
                  <Button
                    type="button"
                    size="xs"
                    variant="outline"
                    onClick={() => setLines((prev) => [...prev, { account_code: accounts[0]?.code || '1120', debit_base: '0', credit_base: '0', description: '' }])}
                  >
                    <Plus className="size-3" />
                    Add Row
                  </Button>
                </div>
                {lines.map((ln, idx) => (
                  <div key={idx} className="grid gap-2 md:grid-cols-12 items-end">
                    <div className="md:col-span-5">
                      <label className="text-[11px] text-muted-foreground">GL Account</label>
                      <Select
                        value={ln.account_code}
                        onChange={(v) => updateLine(idx, { account_code: v })}
                        options={accounts.map((a) => ({ value: a.code, label: `${a.code} — ${a.name_en} (${a.account_type})` }))}
                      />
                    </div>
                    <div className="md:col-span-2">
                      <label className="text-[11px] text-muted-foreground">Debit (USD)</label>
                      <Input type="number" step="any" min="0" value={ln.debit_base} onChange={(e) => updateLine(idx, { debit_base: e.target.value })} />
                    </div>
                    <div className="md:col-span-2">
                      <label className="text-[11px] text-muted-foreground">Credit (USD)</label>
                      <Input type="number" step="any" min="0" value={ln.credit_base} onChange={(e) => updateLine(idx, { credit_base: e.target.value })} />
                    </div>
                    <div className="md:col-span-2">
                      <label className="text-[11px] text-muted-foreground">Line Memo</label>
                      <Input value={ln.description} onChange={(e) => updateLine(idx, { description: e.target.value })} />
                    </div>
                    <div className="md:col-span-1 flex justify-end">
                      <Button
                        type="button"
                        size="xs"
                        variant="destructive"
                        disabled={lines.length <= 2}
                        onClick={() => setLines((prev) => prev.filter((_, i) => i !== idx))}
                      >
                        <Trash2 className="size-3" />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-4">
                <div className="flex items-center gap-4 text-sm tabular">
                  <span>Total Debit: ${totals.dr.toFixed(2)}</span>
                  <span>Total Credit: ${totals.cr.toFixed(2)}</span>
                  <Badge tone={totals.balanced ? 'success' : 'danger'}>
                    {totals.balanced ? 'Balanced (Dr = Cr)' : `Out of balance by $${Math.abs(totals.dr - totals.cr).toFixed(2)}`}
                  </Badge>
                </div>
                <div className="flex gap-2">
                  <Button type="button" variant="outline" onClick={() => setShowCreate(false)}>
                    Cancel
                  </Button>
                  <Button type="submit" disabled={!totals.balanced || postJe.isPending}>
                    {postJe.isPending ? 'Posting...' : 'Post Balanced Journal'}
                  </Button>
                </div>
              </div>
            </form>
        </Modal>

        {isLoading ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">Loading journals...</Card>
        ) : (
          <DataTable columns={columns} data={journals} />
        )}
      </div>
    </ErpShell>
  );
}
