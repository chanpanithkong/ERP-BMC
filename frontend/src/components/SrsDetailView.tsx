'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, FileText, Pencil, RefreshCw, Trash2 } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DocumentChatter } from '@/components/DocumentChatter';
import { ErpShell } from '@/components/ErpShell';
import { buildSrsPayload, initSrsFormState, SrsFieldGrid } from '@/components/SrsFieldInputs';
import { Alert, Badge, Button, Card, Modal, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { Link, useRouter } from '@/i18n/routing';
import { apiFetch, getStoredToken } from '@/lib/api';
import { SRS_SCREENS } from '@/lib/srs-screens';

type RowObj = Record<string, unknown>;

const HIDDEN_LINE_COLS = new Set(['id', 'company_id', 'tenant_id', 'branch_id', 'created_at', 'updated_at', 'deleted_at', 'created_by', 'updated_by', 'version', 'row_version']);

function formatFieldVal(val: unknown): string {
  if (val === null || val === undefined || val === '') return '—';
  if (typeof val === 'object') return JSON.stringify(val);
  return String(val);
}

export function SrsDetailView({ route, id }: { route: string; id: string }) {
  const locale = useLocale();
  const router = useRouter();
  const qc = useQueryClient();
  const cfg = SRS_SCREENS[route];
  const editFields = cfg?.editFields || cfg?.createFields || [];
  const canEdit = cfg?.allowEdit !== false && editFields.length > 0;
  const canDelete = cfg?.allowDelete !== false;

  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const [showEdit, setShowEdit] = useState(false);
  const [formState, setFormState] = useState<Record<string, string>>({});

  const baseUrl = cfg?.apiEndpoint.split('?')[0] || '';

  const { data, isLoading, refetch } = useQuery({
    queryKey: ['srs-detail', route, id],
    queryFn: () => apiFetch<RowObj>(`${baseUrl}/${id}`),
    enabled: Boolean(cfg && id),
  });

  const patchMutation = useMutation({
    mutationFn: () => {
      const rv = typeof data?.row_version === 'number' ? data.row_version : undefined;
      const payload = buildSrsPayload(editFields, formState, rv);
      return apiFetch<RowObj>(`${baseUrl}/${id}`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
      });
    },
    onSuccess: () => {
      setErr('');
      setMsg(locale === 'km' ? 'បានកែប្រែទិន្នន័យដោយជោគជ័យ។' : 'Record updated successfully.');
      setShowEdit(false);
      qc.invalidateQueries({ queryKey: ['srs-detail', route, id] });
      qc.invalidateQueries({ queryKey: ['srs-screen', route] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => apiFetch(`${baseUrl}/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['srs-screen', route] });
      router.push(cfg.route);
    },
    onError: (e: Error) => setErr(e.message),
  });

  const runAction = async (actionKey: string) => {
    try {
      setErr('');
      const res = await apiFetch<RowObj>(`${baseUrl}/${id}/${actionKey}`, {
        method: 'POST',
        body: JSON.stringify({}),
      });
      setMsg(`${actionKey.toUpperCase()} completed (${String(res.status ?? 'OK')}).`);
      qc.invalidateQueries({ queryKey: ['srs-detail', route, id] });
      qc.invalidateQueries({ queryKey: ['srs-screen', route] });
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

  const lines = data && Array.isArray(data.lines) ? (data.lines as RowObj[]) : null;
  const lineCols =
    lines && lines.length > 0 && typeof lines[0] === 'object' && lines[0] !== null
      ? Object.keys(lines[0]).filter((k) => !HIDDEN_LINE_COLS.has(k))
      : [];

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
              {canEdit && data && (
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => {
                    setFormState(initSrsFormState(editFields, data));
                    setShowEdit((v) => !v);
                  }}
                >
                  <Pencil className="size-3.5" />
                  {locale === 'km' ? 'កែប្រែ' : 'Edit'}
                </Button>
              )}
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
              {canDelete && data && (
                <Button
                  size="sm"
                  variant="destructive"
                  disabled={deleteMutation.isPending}
                  onClick={() => {
                    if (window.confirm(locale === 'km' ? 'លុបទិន្នន័យនេះមែនទេ?' : 'Delete this record?')) {
                      deleteMutation.mutate();
                    }
                  }}
                >
                  <Trash2 className="size-3.5" />
                  {locale === 'km' ? 'លុប' : 'Delete'}
                </Button>
              )}
            </div>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Modal
          open={Boolean(showEdit && editFields.length > 0)}
          onClose={() => setShowEdit(false)}
          title={locale === 'km' ? 'កែប្រែទិន្នន័យ' : `Edit ${cfg.titleEn}`}
          size="lg"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              patchMutation.mutate();
            }}
            className="grid gap-3 md:grid-cols-3"
          >
            <SrsFieldGrid
              fields={editFields}
              locale={locale}
              formState={formState}
              onChange={(k, v) => setFormState((prev) => ({ ...prev, [k]: v }))}
            />
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4 md:col-span-3">
              <Button type="button" variant="outline" onClick={() => setShowEdit(false)}>
                {locale === 'km' ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={patchMutation.isPending}>
                {patchMutation.isPending ? 'Saving...' : locale === 'km' ? 'រក្សាទុក' : 'Save Changes'}
              </Button>
            </div>
          </form>
        </Modal>

        <div className="grid gap-5 lg:grid-cols-3 items-start">
          <div className="space-y-5 lg:col-span-2">
            <Card className="p-5">
              {isLoading ? (
                <p className="text-sm text-muted-foreground">{locale === 'km' ? 'កំពុងទាញយកទិន្នន័យ...' : 'Loading record...'}</p>
              ) : data ? (
                <div className="grid gap-3 md:grid-cols-2">
                  {Object.entries(data)
                    .filter(([k]) => k !== 'lines')
                    .map(([k, v]) => (
                      <div key={k} className="rounded-lg border bg-muted/20 p-3">
                        <div className="text-[11px] font-semibold tracking-wider text-muted-foreground uppercase">{k}</div>
                        <div className="mt-1 break-all text-sm font-medium">
                          {k === 'status' && typeof v === 'string' ? (
                            <StatusBadge status={v} />
                          ) : Array.isArray(v) ? (
                            <div className="flex flex-wrap gap-1">
                              {v.length === 0 ? '—' : v.map((it, i) => <Badge key={i} tone="neutral">{formatFieldVal(it)}</Badge>)}
                            </div>
                          ) : (
                            formatFieldVal(v)
                          )}
                        </div>
                      </div>
                    ))}
                </div>
              ) : (
                <Alert tone="warning">Record not found.</Alert>
              )}
            </Card>

            {lines && lines.length > 0 && lineCols.length > 0 && (
              <Card className="p-5">
                <h2 className="mb-3 text-sm font-semibold">
                  {locale === 'km' ? `បន្ទាត់ឯកសារ (${lines.length})` : `Document Line Items (${lines.length})`}
                </h2>
                <div className="overflow-x-auto rounded-lg border">
                  <table className="w-full text-xs">
                    <thead className="bg-muted/40 text-left text-[11px] uppercase text-muted-foreground">
                      <tr>
                        <th className="px-3 py-2">#</th>
                        {lineCols.map((c) => (
                          <th key={c} className="px-3 py-2">{c}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y">
                      {lines.map((ln, idx) => (
                        <tr key={String(ln.id ?? idx)} className="hover:bg-muted/20">
                          <td className="px-3 py-2 font-mono text-muted-foreground">{idx + 1}</td>
                          {lineCols.map((c) => (
                            <td key={c} className="px-3 py-2 font-mono tabular">
                              {formatFieldVal(ln[c])}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </Card>
            )}
          </div>
          <DocumentChatter entityType={route} entityId={id} isKm={locale === 'km'} />
        </div>
      </div>
    </ErpShell>
  );
}
