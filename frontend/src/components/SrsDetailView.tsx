'use client';

import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, FileText, RefreshCw } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DocumentChatter } from '@/components/DocumentChatter';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch, getStoredToken } from '@/lib/api';
import { SRS_SCREENS } from '@/lib/srs-screens';

export function SrsDetailView({ route, id }: { route: string; id: string }) {
  const locale = useLocale();
  const qc = useQueryClient();
  const cfg = SRS_SCREENS[route];
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data, isLoading, refetch } = useQuery({
    queryKey: ['srs-detail', route, id],
    queryFn: () => apiFetch<Record<string, unknown>>(`${cfg.apiEndpoint.split('?')[0]}/${id}`),
    enabled: Boolean(cfg && id),
  });

  const runAction = async (actionKey: string) => {
    try {
      setErr('');
      const res = await apiFetch<Record<string, unknown>>(`${cfg.apiEndpoint.split('?')[0]}/${id}/${actionKey}`, {
        method: 'POST',
        body: JSON.stringify({}),
      });
      setMsg(`${actionKey.toUpperCase()} completed (${String(res.status ?? 'OK')}).`);
      qc.invalidateQueries({ queryKey: ['srs-detail', route, id] });
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };

  const openPdf = async () => {
    if (!cfg?.pdfTemplate) return;
    const token = getStoredToken();
    const res = await fetch(`/api/v1/documents/${cfg.pdfTemplate}/${id}/pdf`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    const blob = await res.blob();
    window.open(URL.createObjectURL(blob), '_blank', 'noopener');
  };

  if (!cfg) {
    return (
      <ErpShell>
        <Alert tone="warning">Unknown route: {route}</Alert>
      </ErpShell>
    );
  }

  return (
    <ErpShell>
      <div className="space-y-5">
        <PageHeader
          title={`${locale === 'km' ? cfg.titleKm : cfg.titleEn} — #${id.slice(0, 8)}`}
          description={`${cfg.id} • Detail View (row_version: ${String(data?.row_version ?? data?.version ?? 1)})`}
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <Link
                href={cfg.route}
                className="inline-flex h-8 items-center gap-1.5 rounded-md border bg-card px-3 text-xs font-medium hover:bg-accent"
              >
                <ArrowLeft className="size-3.5" />
                {locale === 'km' ? 'ត្រឡប់ក្រោយ' : 'Back'}
              </Link>
              <Button variant="outline" size="sm" onClick={() => refetch()}>
                <RefreshCw className="size-3.5" />
                {locale === 'km' ? 'ផ្ទុកឡើងវិញ' : 'Refresh'}
              </Button>
              {(cfg.actions || []).map((a) => (
                <Button key={a.key} size="sm" variant={a.variant || 'default'} onClick={() => runAction(a.key)}>
                  {locale === 'km' ? a.labelKm : a.labelEn}
                </Button>
              ))}
              {cfg.pdfTemplate && (
                <Button size="sm" variant="outline" onClick={openPdf}>
                  <FileText className="size-3.5" />
                  {locale === 'km' ? 'បោះពុម្ព PDF' : 'Print PDF'}
                </Button>
              )}
            </div>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <div className="grid gap-5 lg:grid-cols-3 items-start">
          <Card className="p-5 lg:col-span-2">
            {isLoading ? (
              <p className="text-sm text-muted-foreground">{locale === 'km' ? 'កំពុងទាញយកទិន្នន័យ...' : 'Loading record...'}</p>
            ) : data ? (
              <div className="grid gap-3 md:grid-cols-2">
                {Object.entries(data).map(([k, v]) => (
                  <div key={k} className="rounded-lg border bg-muted/20 p-3">
                    <div className="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">{k}</div>
                    <div className="mt-1 break-all text-sm font-medium">
                      {k === 'status' && typeof v === 'string' ? <StatusBadge status={v} /> : String(v ?? '—')}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <Alert tone="warning">Record not found.</Alert>
            )}
          </Card>
          <DocumentChatter entityType={route} entityId={id} isKm={locale === 'km'} />
        </div>
      </div>
    </ErpShell>
  );
}
