'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Building2, Lock, Plus, Unlock } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, Modal, PageHeader, StatusBadge } from '@/components/ui/primitives';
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
  const t = useTranslations('pages.org');
  const tCommon = useTranslations('common');
  const locale = useLocale();
  const qc = useQueryClient();
  const [brCode, setBrCode] = useState('');
  const [brName, setBrName] = useState('');
  const [ccCode, setCcCode] = useState('');
  const [ccName, setCcName] = useState('');
  const [fyYear, setFyYear] = useState('2027');
  const [branchModalOpen, setBranchModalOpen] = useState(false);
  const [ccModalOpen, setCcModalOpen] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const { data: companies } = useQuery({ queryKey: ['org-companies'], queryFn: () => apiFetch<CompanyRow[]>('/org/companies') });
  const { data: branches } = useQuery({ queryKey: ['org-branches'], queryFn: () => apiFetch<Array<{ id: string; code: string; name_en: string; phone: string | null }>>('/org/branches') });
  const { data: costCenters } = useQuery({ queryKey: ['org-cc'], queryFn: () => apiFetch<Array<{ id: string; code: string; name_en: string }>>('/org/cost-centers') });
  const { data: periods } = useQuery({ queryKey: ['org-periods'], queryFn: () => apiFetch<PeriodRow[]>('/org/periods') });

  const addBranch = useMutation({
    mutationFn: () => apiFetch('/org/branches', { method: 'POST', body: JSON.stringify({ code: brCode, name_en: brName }) }),
    onSuccess: () => {
      setErr('');
      setBrCode('');
      setBrName('');
      setMsg('Branch created.');
      qc.invalidateQueries({ queryKey: ['org-branches'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const addCostCenter = useMutation({
    mutationFn: () => apiFetch('/org/cost-centers', { method: 'POST', body: JSON.stringify({ code: ccCode, name_en: ccName }) }),
    onSuccess: () => {
      setErr('');
      setCcCode('');
      setCcName('');
      setMsg('Cost center created.');
      qc.invalidateQueries({ queryKey: ['org-cc'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const genPeriods = useMutation({
    mutationFn: () => apiFetch('/org/periods/generate', { method: 'POST', body: JSON.stringify({ fiscal_year: Number(fyYear) || 2027 }) }),
    onSuccess: () => {
      setErr('');
      setMsg(`Generated 12 fiscal periods for ${fyYear}.`);
      qc.invalidateQueries({ queryKey: ['org-periods'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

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
        <PageHeader icon={Building2} title={t('title')} description={t('desc')} />
        {err && <Alert tone="danger">{err}</Alert>}
        {msg && <Alert tone="success">{msg}</Alert>}

        <div className="grid gap-4 md:grid-cols-2">
          {companies?.map((c) => (
            <Card key={c.id} className="p-5">
              <div className="flex items-center justify-between">
                <Badge tone="primary">{c.code}</Badge>
                <span className="text-xs text-muted-foreground">
                  {t('baseCcy')}: <strong className="text-foreground">{c.base_currency}</strong>{' '}
                  {c.base_currency_locked ? `(${tCommon('locked')})` : ''}
                </span>
              </div>
              <h2 className="mt-2.5 text-base font-semibold">
                {locale === 'km' && c.legal_name_km ? c.legal_name_km : c.legal_name_en}
              </h2>
              <p className="text-xs text-muted-foreground">{locale === 'km' ? c.legal_name_en : c.legal_name_km}</p>
              <p className="mt-2 text-xs">
                {t('vatTin')}: <span className="font-mono">{c.vat_tin || '—'}</span>
              </p>
            </Card>
          ))}
        </div>

        <Card className="p-5">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold">{t('periodsTitle')}</h2>
            <div className="flex items-center gap-2">
              <Input value={fyYear} onChange={(e) => setFyYear(e.target.value)} className="w-24 font-mono text-xs" />
              <Button size="sm" variant="outline" onClick={() => genPeriods.mutate()} disabled={genPeriods.isPending}>
                + Generate Year
              </Button>
            </div>
          </div>
          <div className="grid gap-2.5 sm:grid-cols-3 md:grid-cols-4">
            {periods?.map((p) => (
              <div key={p.id} className="flex items-center justify-between rounded-lg border bg-muted/20 p-3 text-xs">
                <div>
                  <div className="font-mono font-semibold">{p.period_code}</div>
                  <div className="mt-1">
                    <StatusBadge status={p.status} />
                  </div>
                </div>
                {p.status === 'OPEN' ? (
                  <Button size="sm" variant="outline" onClick={() => closePeriod.mutate(p.id)}>
                    <Lock /> {tCommon('close')}
                  </Button>
                ) : p.status === 'SOFT_CLOSED' ? (
                  <Button size="sm" variant="success" onClick={() => reopenPeriod.mutate(p.id)}>
                    <Unlock /> {tCommon('reopen')}
                  </Button>
                ) : null}
              </div>
            ))}
          </div>
        </Card>

        <Modal open={branchModalOpen} onClose={() => setBranchModalOpen(false)} title="Create Operating Branch" size="md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              addBranch.mutate(undefined, { onSuccess: () => setBranchModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">Branch Code *</label>
              <Input value={brCode} onChange={(e) => setBrCode(e.target.value)} placeholder="Code (e.g. BTB)" required />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">Branch Name *</label>
              <Input value={brName} onChange={(e) => setBrName(e.target.value)} placeholder="Branch Name" required />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setBranchModalOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={addBranch.isPending}>+ Branch</Button>
            </div>
          </form>
        </Modal>

        <Modal open={ccModalOpen} onClose={() => setCcModalOpen(false)} title="Create Cost Center" size="md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              addCostCenter.mutate(undefined, { onSuccess: () => setCcModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">Cost Center Code *</label>
              <Input value={ccCode} onChange={(e) => setCcCode(e.target.value)} placeholder="Code (e.g. CC-OPS)" required />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">Cost Center Name *</label>
              <Input value={ccName} onChange={(e) => setCcName(e.target.value)} placeholder="Cost Center Name" required />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setCcModalOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={addCostCenter.isPending}>+ Cost Center</Button>
            </div>
          </form>
        </Modal>

        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="p-5 space-y-3 text-xs">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold">Branches ({branches?.length || 0})</h2>
              <Button size="xs" variant="outline" onClick={() => setBranchModalOpen(true)}>
                <Plus className="size-3.5" /> + Branch
              </Button>
            </div>
            <div className="space-y-1.5">
              {(branches || []).map((b) => (
                <div key={b.id} className="flex justify-between rounded border px-2.5 py-1.5">
                  <span className="font-mono font-semibold">{b.code}</span>
                  <span>{b.name_en}</span>
                </div>
              ))}
            </div>
          </Card>

          <Card className="p-5 space-y-3 text-xs">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold">Cost Centers ({costCenters?.length || 0})</h2>
              <Button size="xs" variant="outline" onClick={() => setCcModalOpen(true)}>
                <Plus className="size-3.5" /> + Cost Center
              </Button>
            </div>
            <div className="space-y-1.5">
              {(costCenters || []).map((cc) => (
                <div key={cc.id} className="flex justify-between rounded border px-2.5 py-1.5">
                  <span className="font-mono font-semibold">{cc.code}</span>
                  <span>{cc.name_en}</span>
                </div>
              ))}
            </div>
          </Card>
        </div>
      </div>
    </ErpShell>
  );
}
