'use client';

import { useQuery } from '@tanstack/react-query';
import { Download, Eye, FileBarChart2, X } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, PageHeader } from '@/components/ui/primitives';
import { apiFetch, downloadAuthenticatedFile } from '@/lib/api';

interface ReportMeta {
  id: string;
  category: string;
  name_en: string;
  name_km: string;
}

interface ReportPreview {
  report: ReportMeta;
  headers: string[];
  rows: Array<Array<string | number>>;
}

export default function ReportsPage() {
  const t = useTranslations('pages.reports');
  const locale = useLocale();
  const [err, setErr] = useState('');
  const [preview, setPreview] = useState<ReportPreview | null>(null);
  const { data: reports } = useQuery({
    queryKey: ['rpt-catalog'],
    queryFn: () => apiFetch<ReportMeta[]>('/reports'),
  });

  const handleExport = async (reportId: string, fmt: 'pdf' | 'xlsx' | 'csv') => {
    setErr('');
    try {
      await downloadAuthenticatedFile(`/reports/${reportId}/export?fmt=${fmt}`, `${reportId}.${fmt}`);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Export failed');
    }
  };

  const handlePreview = async (reportId: string) => {
    setErr('');
    try {
      const res = await apiFetch<ReportPreview>(`/reports/${reportId}/export?fmt=json`);
      setPreview(res);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Preview failed');
    }
  };

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader icon={FileBarChart2} title={t('title')} description={t('desc')} />

        {err && <Alert tone="danger">{err}</Alert>}

        {preview && (
          <Card>
            <CardHeader>
              <CardTitle>
                {preview.report.id} — {locale === 'km' && preview.report.name_km ? preview.report.name_km : preview.report.name_en} ({preview.rows.length} rows)
              </CardTitle>
              <Button size="sm" variant="outline" onClick={() => setPreview(null)}>
                <X className="size-3.5" /> Close
              </Button>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <table className="w-full border-collapse text-xs">
                <thead>
                  <tr className="border-b text-left text-muted-foreground">
                    {preview.headers.map((h) => (
                      <th key={h} className="px-2 py-1.5 font-medium">{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {preview.rows.slice(0, 25).map((r, i) => (
                    <tr key={i} className="border-b last:border-0">
                      {r.map((cell, j) => (
                        <td key={j} className="px-2 py-1.5 font-mono">{String(cell ?? '')}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
        )}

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
              <div className="mt-4 flex flex-wrap gap-2 text-xs">
                <button
                  type="button"
                  onClick={() => handlePreview(r.id)}
                  className="inline-flex h-8 items-center gap-1 rounded-md border bg-card px-2.5 text-[11px] font-medium hover:bg-accent"
                >
                  <Eye className="size-3" /> Preview
                </button>
                {(['pdf', 'xlsx', 'csv'] as const).map((fmt) => (
                  <button
                    key={fmt}
                    type="button"
                    onClick={() => handleExport(r.id, fmt)}
                    className="inline-flex h-8 items-center gap-1 rounded-md border bg-card px-2.5 text-[11px] font-medium uppercase hover:bg-accent"
                  >
                    <Download className="size-3" /> {fmt}
                  </button>
                ))}
              </div>
            </Card>
          ))}
        </div>
      </div>
    </ErpShell>
  );
}
