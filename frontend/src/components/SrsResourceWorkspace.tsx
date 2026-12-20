'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Download, ExternalLink, FilePlus2, FileText, Pencil, RefreshCw } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { buildSrsPayload, initSrsFormState, SrsFieldGrid } from '@/components/SrsFieldInputs';
import { Alert, Badge, Button, Card, DropdownButton, Modal, PageHeader, StatusBadge } from '@/components/ui/primitives';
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
  const createFields = cfg?.createFields || [];
  const editFields = cfg?.editFields || createFields;
  const canEdit = cfg?.allowEdit !== false && editFields.length > 0;

  const [showCreate, setShowCreate] = useState(initialCreateOpen);
  const [editingRow, setEditingRow] = useState<RowObj | null>(null);
  const [formState, setFormState] = useState<Record<string, string>>(() => initSrsFormState(createFields));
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
      ? (rawData as { items: RowObj[] }).items
      : [];

  const createMutation = useMutation({
    mutationFn: () => {
      const payload = buildSrsPayload(createFields, formState);
      return apiFetch<RowObj>(cfg.createEndpoint || cfg.apiEndpoint, {
        method: 'POST',
        body: JSON.stringify(payload),
      });
    },
    onSuccess: () => {
      setErr('');
      setMsg(locale === 'km' ? 'បានបង្កើតទិន្នន័យដោយជោគជ័យ។' : 'Record created successfully.');
      setShowCreate(false);
      setFormState(initSrsFormState(createFields));
      qc.invalidateQueries({ queryKey: ['srs-screen', route] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const editMutation = useMutation({
    mutationFn: () => {
      if (!editingRow?.id) throw new Error('Missing record id');
      const rv = typeof editingRow.row_version === 'number' ? editingRow.row_version : undefined;
      const payload = buildSrsPayload(editFields, formState, rv);
      const base = cfg.apiEndpoint.split('?')[0];
      return apiFetch<RowObj>(`${base}/${String(editingRow.id)}`, {
        method: 'PATCH',
        body: JSON.stringify(payload),
      });
    },
    onSuccess: () => {
      setErr('');
      setMsg(locale === 'km' ? 'បានកែប្រែទិន្នន័យដោយជោគជ័យ។' : 'Record updated successfully.');
      setEditingRow(null);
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
            {canEdit && (
              <Button
                size="xs"
                variant="outline"
                onClick={() => {
                  setShowCreate(false);
                  setEditingRow(row.original);
                  setFormState(initSrsFormState(editFields, row.original));
                }}
              >
                <Pencil className="size-3" />
                {locale === 'km' ? 'កែប្រែ' : 'Edit'}
              </Button>
            )}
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

  const activeFormFields = editingRow ? editFields : createFields;
  const formVisible = Boolean(editingRow || (showCreate && createFields.length > 0));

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
              {createFields.length > 0 && (
                <Button
                  size="sm"
                  onClick={() => {
                    setEditingRow(null);
                    setFormState(initSrsFormState(createFields));
                    setShowCreate((v) => !v);
                  }}
                >
                  <FilePlus2 className="size-3.5" />
                  {locale === 'km' ? 'បង្កើតថ្មី' : 'New Record'}
                </Button>
              )}
            </div>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Modal
          open={Boolean(formVisible && activeFormFields.length > 0)}
          onClose={() => {
            setShowCreate(false);
            setEditingRow(null);
          }}
          title={
            editingRow
              ? `${locale === 'km' ? 'កែប្រែទិន្នន័យ' : 'Edit'} ${cfg.titleEn} — #${String(editingRow.id).slice(0, 8)}`
              : locale === 'km'
                ? 'បង្កើតទិន្នន័យថ្មី'
                : `Create New ${cfg.titleEn}`
          }
          size="lg"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (editingRow) editMutation.mutate();
              else createMutation.mutate();
            }}
            className="grid gap-3 md:grid-cols-3"
          >
            {err && (
              <div className="md:col-span-3">
                <Alert tone="danger">{err}</Alert>
              </div>
            )}
            <SrsFieldGrid
              fields={activeFormFields}
              locale={locale}
              formState={formState}
              onChange={(k, v) => setFormState((prev) => ({ ...prev, [k]: v }))}
            />
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4 md:col-span-3">
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  setShowCreate(false);
                  setEditingRow(null);
                }}
              >
                {locale === 'km' ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={createMutation.isPending || editMutation.isPending}>
                {createMutation.isPending || editMutation.isPending
                  ? 'Saving...'
                  : locale === 'km'
                    ? 'រក្សាទុក'
                    : 'Save'}
              </Button>
            </div>
          </form>
        </Modal>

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
