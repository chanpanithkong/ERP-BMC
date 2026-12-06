'use client';

import { useQuery } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import {
  BookOpenCheck,
  CalendarRange,
  CheckCircle2,
  Download,
  Eye,
  FileBarChart2,
  FolderKanban,
  Scale,
  Search,
  X,
} from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useMemo, useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import {
  Alert,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  DropdownButton,
  Input,
  PageHeader,
  StatCard,
  StatusBadge,
} from '@/components/ui/primitives';
import { apiFetch, downloadAuthenticatedFile } from '@/lib/api';
import { cn } from '@/lib/utils';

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

interface TrialBalance {
  total_debit: string;
  total_credit: string;
  balanced: boolean;
}

export default function ReportsPage() {
  const t = useTranslations('pages.reports');
  const locale = useLocale();
  const isKm = locale === 'km';
  const [mode, setMode] = useState<'explorer' | 'journal'>('explorer');
  const [categoryFilter, setCategoryFilter] = useState<string>('ALL');
  const [query, setQuery] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [err, setErr] = useState('');
  const [preview, setPreview] = useState<ReportPreview | null>(null);

  const { data: reports } = useQuery({
    queryKey: ['rpt-catalog'],
    queryFn: () => apiFetch<ReportMeta[]>('/reports'),
  });

  const { data: tb } = useQuery({
    queryKey: ['rpt-gl-tb'],
    queryFn: () => apiFetch<TrialBalance>('/accounting/statements/trial-balance'),
  });

  const { data: journals } = useQuery({
    queryKey: ['rpt-gl-journals'],
    queryFn: () => apiFetch<JeRow[]>('/accounting/journals'),
  });

  const categories = useMemo(() => {
    const cats = Array.from(new Set((reports ?? []).map((r) => r.category)));
    return ['ALL', ...cats];
  }, [reports]);

  const filteredReports = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (reports ?? []).filter((r) => {
      if (categoryFilter !== 'ALL' && r.category !== categoryFilter) return false;
      if (!q) return true;
      return (
        r.id.toLowerCase().includes(q) ||
        r.name_en.toLowerCase().includes(q) ||
        r.name_km.toLowerCase().includes(q) ||
        r.category.toLowerCase().includes(q)
      );
    });
  }, [reports, categoryFilter, query]);

  const filteredJournals = useMemo(() => {
    return (journals ?? []).filter((j) => {
      if (dateFrom && j.posting_date < dateFrom) return false;
      if (dateTo && j.posting_date > dateTo) return false;
      return true;
    });
  }, [journals, dateFrom, dateTo]);

  const buildDateParams = () => {
    const sp = new URLSearchParams();
    if (dateFrom) sp.set('from_date', dateFrom);
    if (dateTo) sp.set('to_date', dateTo);
    const s = sp.toString();
    return s ? `&${s}` : '';
  };

  const handleExport = async (reportId: string, fmt: 'pdf' | 'xlsx' | 'csv') => {
    setErr('');
    try {
      await downloadAuthenticatedFile(`/reports/${reportId}/export?fmt=${fmt}${buildDateParams()}`, `${reportId}.${fmt}`);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Export failed');
    }
  };

  const handlePreview = async (reportId: string) => {
    setErr('');
    try {
      const res = await apiFetch<ReportPreview>(`/reports/${reportId}/export?fmt=json${buildDateParams()}`);
      setPreview(res);
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Preview failed');
    }
  };

  const jeCols: ColumnDef<JeRow>[] = [
    { accessorKey: 'je_no', header: isKm ? 'លេខ JE' : 'JE No', cell: ({ row }) => <span className="font-mono font-semibold text-primary">{row.original.je_no}</span> },
    { accessorKey: 'posting_date', header: isKm ? 'កាលបរិច្ឆេទ' : 'Date', cell: ({ row }) => <span className="tabular">{row.original.posting_date}</span> },
    { accessorKey: 'source_type', header: isKm ? 'ប្រភព' : 'Source', cell: ({ row }) => <Badge tone="info">{row.original.source_type || 'MANUAL'}</Badge> },
    { accessorKey: 'description', header: isKm ? 'បរិយាយ' : 'Description' },
    { accessorKey: 'total_debit_base', header: isKm ? 'ឥណពន្ធ ($)' : 'Debit ($)', cell: ({ row }) => <span className="font-mono tabular">${Number(row.original.total_debit_base).toFixed(2)}</span> },
    { accessorKey: 'total_credit_base', header: isKm ? 'ឥណទាន ($)' : 'Credit ($)', cell: ({ row }) => <span className="font-mono tabular">${Number(row.original.total_credit_base).toFixed(2)}</span> },
    { accessorKey: 'status', header: isKm ? 'ស្ថានភាព' : 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={FileBarChart2}
          title={t('title')}
          description={t('desc')}
          actions={
            <div className="inline-flex rounded-xl border border-border bg-muted/40 p-1 text-xs font-medium">
              <button
                type="button"
                onClick={() => setMode('explorer')}
                className={cn(
                  'inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-3 py-1.5 transition-all',
                  mode === 'explorer' ? 'bg-card text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
                )}
              >
                <FolderKanban className="size-3.5" />
                <span className="khmer-safe">{isKm ? 'មជ្ឈមណ្ឌលរបាយការណ៍' : 'Report Explorer'}</span>
              </button>
              <button
                type="button"
                onClick={() => setMode('journal')}
                className={cn(
                  'inline-flex cursor-pointer items-center gap-1.5 rounded-lg px-3 py-1.5 transition-all',
                  mode === 'journal' ? 'bg-card text-foreground shadow-sm' : 'text-muted-foreground hover:text-foreground'
                )}
              >
                <BookOpenCheck className="size-3.5" />
                <span className="khmer-safe">{isKm ? 'ទិនានុប្បវត្តិទ្វេភាគ' : 'Double-Entry Journal'}</span>
              </button>
            </div>
          }
        />

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <StatCard
            icon={FileBarChart2}
            label={isKm ? 'របាយការណ៍សរុប (SRS M22)' : 'Standard Reports (M22)'}
            value={reports?.length ?? 32}
            hint={isKm ? 'នាំចេញ PDF / XLSX / CSV' : 'Direct PDF / XLSX / CSV exports'}
            tone="default"
          />
          <StatCard
            icon={Scale}
            label={isKm ? 'សមតុល្យសៀវភៅធំ (Dr / Cr)' : 'GL Trial Balance'}
            value={tb ? `$${Number(tb.total_debit).toLocaleString(undefined, { minimumFractionDigits: 2 })}` : '—'}
            hint={
              tb
                ? tb.balanced
                  ? isKm
                    ? `តុល្យភាពត្រឹមត្រូវ (Cr $${Number(tb.total_credit).toFixed(2)})`
                    : `BALANCED (Cr $${Number(tb.total_credit).toFixed(2)})`
                  : 'UNBALANCED'
                : 'Checking GL ledger...'
            }
            tone={tb?.balanced ? 'success' : 'warning'}
          />
          <StatCard
            icon={BookOpenCheck}
            label={isKm ? 'កំណត់ត្រាទិនានុប្បវត្តិ' : 'Posted Journal Entries'}
            value={journals?.length ?? 0}
            hint={isKm ? 'PR-01..PR-28 ស្វ័យប្រវត្តិ' : 'Automated PR-01..PR-28 entries'}
            tone="info"
          />
          <StatCard
            icon={CheckCircle2}
            label={isKm ? 'ប្រភេទរបាយការណ៍' : 'Analytics Domains'}
            value={Math.max(0, categories.length - 1)}
            hint={isKm ? 'គណនេយ្យ លក់ ស្តុក ប្រាក់បៀវត្សរ៍' : 'Finance, Sales, Inventory, HR'}
            tone="gold"
          />
        </div>

        {err && <Alert tone="danger">{err}</Alert>}

        <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
          {mode === 'explorer' ? (
            <div className="flex flex-wrap items-center gap-1.5">
              {categories.map((cat) => (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setCategoryFilter(cat)}
                  className={cn(
                    'cursor-pointer rounded-lg px-2.5 py-1 text-xs font-medium transition-colors',
                    categoryFilter === cat
                      ? 'bg-accent font-semibold text-primary'
                      : 'text-muted-foreground hover:bg-muted hover:text-foreground'
                  )}
                >
                  {cat === 'ALL' ? (isKm ? `ទាំងអស់ (${reports?.length ?? 32})` : `All (${reports?.length ?? 32})`) : cat}
                </button>
              ))}
            </div>
          ) : (
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="font-semibold text-foreground">
                {isKm ? 'ផ្ទៀងផ្ទាត់តុល្យភាពសៀវភៅធំ៖' : 'Double-Entry Ledger Proof:'}
              </span>
              {tb && (
                <Badge tone={tb.balanced ? 'success' : 'danger'} dot>
                  {tb.balanced ? 'BALANCED' : 'UNBALANCED'} · Dr ${Number(tb.total_debit).toFixed(2)} = Cr $
                  {Number(tb.total_credit).toFixed(2)}
                </Badge>
              )}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-2">
            {mode === 'explorer' && (
              <div className="relative w-52">
                <Search className="pointer-events-none absolute top-1/2 left-2.5 size-3.5 -translate-y-1/2 text-muted-foreground" />
                <Input
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder={isKm ? 'ស្វែងរករបាយការណ៍...' : 'Search RPT code or title...'}
                  className="h-8 pl-8 text-xs"
                />
              </div>
            )}
            <div className="flex items-center gap-1.5 text-xs">
              <CalendarRange className="size-3.5 text-muted-foreground" />
              <Input
                type="date"
                value={dateFrom}
                onChange={(e) => setDateFrom(e.target.value)}
                aria-label="From date"
                className="h-8 w-36 text-xs"
              />
              <span className="text-muted-foreground">–</span>
              <Input
                type="date"
                value={dateTo}
                onChange={(e) => setDateTo(e.target.value)}
                aria-label="To date"
                className="h-8 w-36 text-xs"
              />
            </div>
          </div>
        </Card>

        {mode === 'explorer' && (
          <>
            {preview && (
              <Card>
                <CardHeader>
                  <CardTitle>
                    {preview.report.id} — {isKm && preview.report.name_km ? preview.report.name_km : preview.report.name_en} (
                    {preview.rows.length} {isKm ? 'ជួរ' : 'rows'})
                  </CardTitle>
                  <Button size="sm" variant="outline" onClick={() => setPreview(null)}>
                    <X className="size-3.5" /> {isKm ? 'បិទ' : 'Close'}
                  </Button>
                </CardHeader>
                <CardContent className="overflow-x-auto scrollbar-thin">
                  <table className="w-full border-collapse text-xs">
                    <thead>
                      <tr className="border-b text-left text-muted-foreground">
                        {preview.headers.map((h) => (
                          <th key={h} className="px-2 py-1.5 font-medium">
                            {h}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {preview.rows.slice(0, 25).map((r, i) => (
                        <tr key={i} className="border-b last:border-0 hover:bg-muted/30">
                          {r.map((cell, j) => (
                            <td key={j} className="px-2 py-1.5 font-mono tabular">
                              {String(cell ?? '')}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </CardContent>
              </Card>
            )}

            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {filteredReports.map((r) => (
                <Card key={r.id} className="flex flex-col justify-between p-4 transition-all hover:border-primary/30">
                  <div>
                    <Badge tone="primary" dot>
                      {r.id} · {r.category}
                    </Badge>
                    <h2 className="mt-2.5 text-sm font-semibold khmer-safe">
                      {isKm && r.name_km ? r.name_km : r.name_en}
                    </h2>
                    <p className="mt-0.5 text-xs text-muted-foreground khmer-safe">
                      {isKm ? r.name_en : r.name_km}
                    </p>
                  </div>
                  <div className="mt-4 flex flex-wrap items-center gap-2 text-xs">
                    <Button size="sm" variant="outline" onClick={() => handlePreview(r.id)}>
                      <Eye className="size-3.5" /> {isKm ? 'មើលជាមុន' : 'Preview'}
                    </Button>
                    <DropdownButton
                      size="sm"
                      variant="outline"
                      icon={Download}
                      label={isKm ? 'ទាញយក (Export)' : 'Export'}
                      align="start"
                      items={[
                        {
                          key: 'pdf',
                          label: isKm ? 'នាំចេញជា PDF' : 'Export PDF Document',
                          sub: `${r.id}.pdf`,
                          icon: Download,
                          onSelect: () => handleExport(r.id, 'pdf'),
                        },
                        {
                          key: 'xlsx',
                          label: isKm ? 'នាំចេញជា Excel (.xlsx)' : 'Export Excel Workbook',
                          sub: `${r.id}.xlsx`,
                          icon: Download,
                          onSelect: () => handleExport(r.id, 'xlsx'),
                        },
                        {
                          key: 'csv',
                          label: isKm ? 'នាំចេញជា CSV' : 'Export CSV Data',
                          sub: `${r.id}.csv`,
                          icon: Download,
                          onSelect: () => handleExport(r.id, 'csv'),
                        },
                      ]}
                    />
                  </div>
                </Card>
              ))}
            </div>
          </>
        )}

        {mode === 'journal' && (
          <DataTable
            columns={jeCols}
            data={filteredJournals}
            searchPlaceholder={isKm ? 'ស្វែងរកលេខ JE ឬបរិយាយ...' : 'Search JE number, source, or description...'}
          />
        )}
      </div>
    </ErpShell>
  );
}
