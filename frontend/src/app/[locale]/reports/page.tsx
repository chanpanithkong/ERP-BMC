'use client';

import { useQuery } from '@tanstack/react-query';
import { Download, FileBarChart2 } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { ErpShell } from '@/components/ErpShell';
import { Badge, Card, PageHeader } from '@/components/ui/primitives';
import { apiFetch, getExportUrl } from '@/lib/api';

interface ReportMeta {
  id: string;
  category: string;
  name_en: string;
  name_km: string;
}

export default function ReportsPage() {
  const t = useTranslations('pages.reports');
  const locale = useLocale();
  const { data: reports } = useQuery({
    queryKey: ['rpt-catalog'],
    queryFn: () => apiFetch<ReportMeta[]>('/reports'),
  });

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader icon={FileBarChart2} title={t('title')} description={t('desc')} />

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {reports?.map((r) => (
            <Card key={r.id} className="flex flex-col justify-between p-4 transition-all hover:border-primary/30">
              <div>
                <Badge tone="primary">
                  {r.id} · {r.category}
                </Badge>
                <h2 className="mt-2.5 text-sm font-semibold">{locale === 'km' && r.name_km ? r.name_km : r.name_en}</h2>
                <p className="mt-0.5 text-xs text-muted-foreground">{locale === 'km' ? r.name_en : r.name_km}</p>
              </div>
              <div className="mt-4 flex gap-2 text-xs">
                {(['pdf', 'xlsx', 'csv'] as const).map((fmt) => (
                  <a
                    key={fmt}
                    href={getExportUrl(r.id, fmt)}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex h-8 items-center gap-1 rounded-md border bg-card px-2.5 text-[11px] font-medium uppercase hover:bg-accent"
                  >
                    <Download className="size-3" /> {fmt}
                  </a>
                ))}
              </div>
            </Card>
          ))}
        </div>
      </div>
    </ErpShell>
  );
}
