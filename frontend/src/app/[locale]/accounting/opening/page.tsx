'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Calculator, Plus, Scale, Trash2 } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useMemo, useState } from 'react';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, PageHeader, Select } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface CoaOption {
  code: string;
  name_en: string;
  account_type: string;
}

interface OpeningLine {
  account_code: string;
  debit_base: string;
  credit_base: string;
  description: string;
}

export default function OpeningBalancesWizardPage() {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();

  const [postingDate, setPostingDate] = useState(new Date().toISOString().slice(0, 10));
  const [description, setDescription] = useState('Opening Balances Cutover');
  const [lines, setLines] = useState<OpeningLine[]>([
    { account_code: '1120', debit_base: '10000.00', credit_base: '0', description: 'Opening Cash at Bank' },
    { account_code: '3100', debit_base: '0', credit_base: '10000.00', description: 'Opening Share Capital' },
  ]);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: accounts = [] } = useQuery({
    queryKey: ['acc-coa-opening'],
    queryFn: () => apiFetch<CoaOption[]>('/accounting/accounts'),
  });

  const totals = useMemo(() => {
    const dr = lines.reduce((acc, l) => acc + Number(l.debit_base || 0), 0);
    const cr = lines.reduce((acc, l) => acc + Number(l.credit_base || 0), 0);
    const diff = dr - cr;
    return { dr, cr, diff, balanced: Math.abs(diff) < 0.0001 && dr > 0 };
  }, [lines]);

  const autoBalanceToEquity = () => {
    if (Math.abs(totals.diff) < 0.0001) return;
    const equityCode = accounts.find((a) => a.code === '3200')?.code || accounts.find((a) => a.account_type === 'EQUITY')?.code || '3100';
    if (totals.diff > 0) {
      setLines((prev) => [
        ...prev,
        {
          account_code: equityCode,
          debit_base: '0',
          credit_base: totals.diff.toFixed(2),
          description: 'Auto-balanced Opening Equity Offset',
        },
      ]);
    } else {
      setLines((prev) => [
        ...prev,
        {
          account_code: equityCode,
          debit_base: Math.abs(totals.diff).toFixed(2),
          credit_base: '0',
          description: 'Auto-balanced Opening Equity Offset',
        },
      ]);
    }
  };

  const postOpening = useMutation({
    mutationFn: () =>
      apiFetch<{ id: string; je_no: string; total_debit_base: string }>('/accounting/opening-balances/post', {
        method: 'POST',
        body: JSON.stringify({
          posting_date: postingDate,
          description,
          lines,
        }),
      }),
    onSuccess: (res) => {
      setErr('');
      setMsg(`Opening Balances posted as Journal ${res.je_no} ($${Number(res.total_debit_base).toFixed(2)}).`);
      qc.invalidateQueries({ queryKey: ['acc-journals-all'] });
      qc.invalidateQueries({ queryKey: ['acc-tb'] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const updateLine = (idx: number, patch: Partial<OpeningLine>) => {
    setLines((prev) => prev.map((l, i) => (i === idx ? { ...l, ...patch } : l)));
  };

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={Scale}
          title={isKm ? 'អ្នកជំនួយសមតុល្យដើមគ្រា (UI-GL-08)' : 'Opening Balances Wizard (UI-GL-08)'}
          description="Cut over starting Trial Balance positions across Asset, Liability, and Equity GL accounts cleanly (Dr = Cr)"
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Card className="p-5">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              postOpening.mutate();
            }}
            className="space-y-4"
          >
            <div className="grid gap-3 md:grid-cols-3">
              <div className="space-y-1">
                <label className="text-xs text-muted-foreground">Cutover Posting Date *</label>
                <Input required type="date" value={postingDate} onChange={(e) => setPostingDate(e.target.value)} />
              </div>
              <div className="space-y-1 md:col-span-2">
                <label className="text-xs text-muted-foreground">Cutover Description *</label>
                <Input required value={description} onChange={(e) => setDescription(e.target.value)} />
              </div>
            </div>

            <div className="space-y-2 rounded-lg border p-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                  Opening Trial Balance Rows
                </span>
                <div className="flex gap-2">
                  {!totals.balanced && Math.abs(totals.diff) >= 0.01 && (
                    <Button type="button" size="xs" variant="outline" onClick={autoBalanceToEquity}>
                      <Calculator className="size-3" />
                      Auto-Balance to Equity
                    </Button>
                  )}
                  <Button
                    type="button"
                    size="xs"
                    variant="outline"
                    onClick={() =>
                      setLines((prev) => [
                        ...prev,
                        { account_code: accounts[0]?.code || '1110', debit_base: '0', credit_base: '0', description: 'Opening Balance' },
                      ])
                    }
                  >
                    <Plus className="size-3" />
                    Add Account Row
                  </Button>
                </div>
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
                    <label className="text-[11px] text-muted-foreground">Memo</label>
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

            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-4 text-sm tabular">
                <span>Total Debit: ${totals.dr.toFixed(2)}</span>
                <span>Total Credit: ${totals.cr.toFixed(2)}</span>
                <Badge tone={totals.balanced ? 'success' : 'danger'}>
                  {totals.balanced ? 'Trial Balance Tied (Dr = Cr)' : `Diff: $${totals.diff.toFixed(2)}`}
                </Badge>
              </div>
              <Button type="submit" disabled={!totals.balanced || postOpening.isPending}>
                {postOpening.isPending ? 'Posting...' : 'Post Opening Balances Journal'}
              </Button>
            </div>
          </form>
        </Card>
      </div>
    </ErpShell>
  );
}
