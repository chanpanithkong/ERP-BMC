'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Building2, Lock, Unlock } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { ErpShell } from '@/components/ErpShell';
import { Badge, Button, Card, PageHeader, StatusBadge } from '@/components/ui/primitives';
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
        <PageHeader icon={Building2} title={t('title')} description={t('desc')} />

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
          <h2 className="mb-3 text-sm font-semibold">{t('periodsTitle')}</h2>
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
      </div>
    </ErpShell>
  );
}
