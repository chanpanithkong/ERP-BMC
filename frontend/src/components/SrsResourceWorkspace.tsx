'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Download, ExternalLink, FilePlus2, FileText, RefreshCw } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, DropdownButton, Input, PageHeader, Select, StatusBadge } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch, getStoredToken } from '@/lib/api';
import { SRS_SCREENS } from '@/lib/srs-screens';

type RowObj = Record<string, unknown>;

export function SrsResourceWorkspace({
  route,
  initialCreateOpen = false,
}: {
  route: string;
  initialCreateOpen?: boolean;
}) {
  const locale = useLocale();
  const qc = useQueryClient();
  const cfg = SRS_SCREENS[route];

  const [showCreate, setShowCreate] = useState(initialCreateOpen);
  const [formState, setFormState] = useState<Record<string, string>>(() => {
    const init: Record<string, string> = {};
    for (const f of cfg?.createFields || []) {
      init[f.key] = f.defaultValue ?? '';
    }
    return init;
  });
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: rawData, isLoading, refetch } = useQuery({
    queryKey: ['srs-screen', route],
    queryFn: () => apiFetch<RowObj[] | { items: RowObj[] }>(cfg.apiEndpoint),
    enabled: Boolean(cfg),
  });

  const rows: RowObj[] = Array.isArray(rawData)
    ? rawData
    : Array.isArray((rawData as { items?: RowObj[] } | undefined)?.items)
      ? ((rawData as { items: RowObj[] }).items)
      : [];

  const createMutation = useMutation({
    mutationFn: () => {
      const payload: Record<string, unknown> = {};
      for (const f of cfg.createFields || []) {
        const val = formState[f.key] ?? '';
        if (f.type === 'boolean') payload[f.key] = val === 'true' || val === '1';
        else if (f.type === 'number') payload[f.key] = Number(val || 0);
        else payload[f.key] = val;
      }
      return apiFetch<RowObj>(cfg.createEndpoint || cfg.apiEndpoint, {
        method: 'POST',
        body: JSON.stringify(payload),
      });
    },
    onSuccess: () => {
      setErr('');
      setMsg(locale === 'km' ? 'បានបង្កើតទិន្នន័យដោយជោគជ័យ។' : 'Record created successfully.');
      setShowCreate(false);
      qc.invalidateQueries({ queryKey: ['srs-screen', route] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const runAction = async (rowId: string, actionKey: string) => {
    try {
      setErr('');
      const base = cfg.apiEndpoint.split('?')[0];
      const res = await apiFetch<Record<string, unknown>>(`${base}/${rowId}/${actionKey}`, {
        method: 'POST',
        body: JSON.stringify({}),
      });
      setMsg(`${actionKey.toUpperCase()} completed${res.status ? ` (${String(res.status)})` : ''}.`);
      qc.invalidateQueries({ queryKey: ['srs-screen', route] });
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };

  const openPdf = async (rowId: string) => {
    if (!cfg.pdfTemplate) return;
    const token = getStoredToken();
    const res = await fetch(`/api/v1/documents/${cfg.pdfTemplate}/${rowId}/pdf`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    window.open(url, '_blank', 'noopener');
  };

  const exportCsv = () => {
    if (!rows.length) return;
    const headers = cfg.columns.map((c) => c.key);
    const csvLines = [
      headers.join(','),
      ...rows.map((r) => headers.map((h) => `"${String(r[h] ?? '').replace(/"/g, '""')}"`).join(',')),
    ];
    const blob = new Blob(['\uFEFF' + csvLines.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${cfg.id}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!cfg) {
    return (
      <ErpShell>
        <Alert tone="warning">Screen configuration not found for route {route}.</Alert>
      </ErpShell>
    );
  }

  const title = locale === 'km' ? cfg.titleKm : cfg.titleEn;

  const columns: ColumnDef<RowObj, unknown>[] = [
    ...cfg.columns.map<ColumnDef<RowObj, unknown>>((col) => ({
      accessorKey: col.key,
      header: locale === 'km' ? col.labelKm : col.labelEn,
      cell: ({ getValue }) => {
        const val = getValue();
        if (col.key === 'status' && typeof val === 'string') {
          return <StatusBadge status={val} />;
        }
        if (typeof val === 'boolean') {
          return <Badge tone={val ? 'success' : 'neutral'}>{val ? 'YES' : 'NO'}</Badge>;
        }
        return <span className="tabular">{String(val ?? '—')}</span>;
      },
    })),
    {
      id: '_actions',
      header: locale === 'km' ? 'សកម្មភាព' : 'Actions',
      cell: ({ row }) => {
        const rid = String(row.original.id ?? '');
        if (!rid) return null;
        return (
          <div className="flex flex-wrap items-center gap-1.5">
            <Link
              href={`${cfg.route}/${rid}`}
              className="inline-flex h-7 items-center gap-1 rounded-md border bg-card px-2 text-xs font-medium hover:bg-accent"
            >
              <ExternalLink className="size-3" />
              {locale === 'km' ? 'លម្អិត' : 'Detail'}
            </Link>
            {(cfg.actions || []).length === 1 && (
              <Button
                size="xs"
                variant={cfg.actions![0].variant || 'outline'}
                onClick={() => runAction(rid, cfg.actions![0].key)}
              >
                {locale === 'km' ? cfg.actions![0].labelKm : cfg.actions![0].labelEn}
              </Button>
            )}
            {(cfg.actions || []).length > 1 && (
              <DropdownButton
                size="xs"
                label={locale === 'km' ? 'សកម្មភាព' : 'Actions'}
                items={(cfg.actions || []).map((act) => ({
                  key: act.key,
                  label: locale === 'km' ? act.labelKm : act.labelEn,
                  danger: act.variant === 'destructive',
                  onSelect: () => runAction(rid, act.key),
                }))}
              />
            )}
            {cfg.pdfTemplate && (
              <Button size="sm" variant="outline" className="h-7 px-2 text-xs" onClick={() => openPdf(rid)}>
                <FileText className="size-3" />
                PDF
              </Button>
            )}
          </div>
        );
      },
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-5">
        <PageHeader
          title={title}
          description={`${cfg.id} • ${cfg.module} • API: ${cfg.apiEndpoint}`}
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <Button variant="outline" size="sm" onClick={() => refetch()}>
                <RefreshCw className="size-3.5" />
                {locale === 'km' ? 'ផ្ទុកឡើងវិញ' : 'Refresh'}
              </Button>
              <Button variant="outline" size="sm" onClick={exportCsv}>
                <Download className="size-3.5" />
                CSV
              </Button>
              {cfg.createFields && cfg.createFields.length > 0 && (
                <Button size="sm" onClick={() => setShowCreate((v) => !v)}>
                  <FilePlus2 className="size-3.5" />
                  {locale === 'km' ? 'បង្កើតថ្មី' : 'New Record'}
                </Button>
              )}
            </div>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        {showCreate && cfg.createFields && cfg.createFields.length > 0 && (
          <Card className="p-5">
            <h2 className="mb-3 text-sm font-semibold">
              {locale === 'km' ? 'បង្កើតទិន្នន័យថ្មី' : `Create New ${cfg.titleEn}`}
            </h2>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                createMutation.mutate();
              }}
              className="grid gap-3 md:grid-cols-3"
            >
              {cfg.createFields.map((f) => (
                <div key={f.key} className="space-y-1">
                  <label className="text-xs font-medium text-muted-foreground">
                    {locale === 'km' ? f.labelKm : f.labelEn}
                  </label>
                  {f.type === 'boolean' ? (
                    <Select
                      value={formState[f.key] || 'true'}
                      onChange={(val) => setFormState((prev) => ({ ...prev, [f.key]: val }))}
                      searchable={false}
                      options={[
                        { value: 'true', label: locale === 'km' ? 'បាទ/ចាស (Yes)' : 'Yes (Active)' },
                        { value: 'false', label: locale === 'km' ? 'ទេ (No)' : 'No (Inactive)' },
                      ]}
                    />
                  ) : (
                    <Input
                      type={f.type === 'number' ? 'number' : f.type === 'date' ? 'date' : 'text'}
                      required={f.required}
                      value={formState[f.key] ?? ''}
                      onChange={(e) => setFormState((prev) => ({ ...prev, [f.key]: e.target.value }))}
                    />
                  )}
                </div>
              ))}
              <div className="flex items-end gap-2 md:col-span-3">
                <Button type="submit" disabled={createMutation.isPending}>
                  {createMutation.isPending ? 'Saving...' : locale === 'km' ? 'រក្សាទុក' : 'Save'}
                </Button>
                <Button type="button" variant="outline" onClick={() => setShowCreate(false)}>
                  {locale === 'km' ? 'បោះបង់' : 'Cancel'}
                </Button>
              </div>
            </form>
          </Card>
        )}

        {isLoading ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">
            {locale === 'km' ? 'កំពុងទាញយកទិន្នន័យ...' : 'Loading records...'}
          </Card>
        ) : (
          <DataTable columns={columns} data={rows} />
        )}
      </div>
    </ErpShell>
  );
}
