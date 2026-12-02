'use client';

import { useQuery } from '@tanstack/react-query';
import { Download } from 'lucide-react';
import { ErpShell } from '@/components/ErpShell';
import { apiFetch, getExportUrl } from '@/lib/api';

interface ReportMeta {
  id: string;
  category: string;
  name_en: string;
  name_km: string;
}

export default function ReportsPage() {
  const { data: reports } = useQuery({
    queryKey: ['rpt-catalog'],
    queryFn: () => apiFetch<ReportMeta[]>('/reports'),
  });

  return (
    <ErpShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-bold">Reports & Analytics Center (M22 — 30 Reports)</h1>
          <p className="text-xs text-muted-foreground">Bilingual PDF (WeasyPrint Noto Sans Khmer), Excel (.xlsx) & CSV Exports</p>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {reports?.map((r) => (
            <div key={r.id} className="flex flex-col justify-between rounded-xl border border-border bg-card p-4">
              <div>
                <span className="rounded bg-primary/10 px-2 py-0.5 text-[10px] font-bold text-primary">
                  {r.id} • {r.category}
                </span>
                <h2 className="mt-2 text-sm font-bold">{r.name_en}</h2>
                <p className="text-xs text-muted-foreground">{r.name_km}</p>
              </div>
              <div className="mt-4 flex gap-2 text-[11px]">
                <a href={getExportUrl(r.id, 'pdf')} target="_blank" rel="noreferrer" className="flex items-center gap-1 rounded border border-border px-2 py-1 hover:bg-muted">
                  <Download className="h-3 w-3" /> PDF
                </a>
                <a href={getExportUrl(r.id, 'xlsx')} target="_blank" rel="noreferrer" className="flex items-center gap-1 rounded border border-border px-2 py-1 hover:bg-muted">
                  <Download className="h-3 w-3" /> XLSX
                </a>
                <a href={getExportUrl(r.id, 'csv')} target="_blank" rel="noreferrer" className="flex items-center gap-1 rounded border border-border px-2 py-1 hover:bg-muted">
                  <Download className="h-3 w-3" /> CSV
                </a>
              </div>
            </div>
          ))}
        </div>
      </div>
    </ErpShell>
  );
}
