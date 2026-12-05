'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Database, Settings } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, PageHeader } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface AuditRow {
  id: string;
  entity_type: string;
  action: string;
  ip_address: string | null;
  created_at: string;
}

const auditCols: ColumnDef<AuditRow>[] = [
  { accessorKey: 'created_at', header: 'Timestamp' },
  { accessorKey: 'entity_type', header: 'Entity' },
  { accessorKey: 'action', header: 'Action', cell: ({ row }) => <Badge tone="primary">{row.original.action}</Badge> },
  { accessorKey: 'ip_address', header: 'IP Address' },
];

export default function AdminPage() {
  const t = useTranslations('pages.admin');
  const qc = useQueryClient();
  const [backupMsg, setBackupMsg] = useState('');
  const [chainMsg, setChainMsg] = useState('');
  const [importMsg, setImportMsg] = useState('');
  const [errMsg, setErrMsg] = useState('');
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [intName, setIntName] = useState('');
  const [intProvider, setIntProvider] = useState('WEBHOOK');
  const [intUrl, setIntUrl] = useState('https://hooks.ictbmc.com/erp-events');
  const { data: logs } = useQuery({ queryKey: ['sys-audit'], queryFn: () => apiFetch<AuditRow[]>('/admin/audit-logs') });
  const { data: seqs } = useQuery({ queryKey: ['sys-seq'], queryFn: () => apiFetch<Array<{ doc_type: string; prefix: string; seq_year: number; current_value: number }>>('/admin/sequences') });
  const { data: imports } = useQuery({ queryKey: ['sys-imports'], queryFn: () => apiFetch<Array<{ id: string; entity_type: string; file_name: string; status: string; total_rows: number; success_rows: number; error_rows: number }>>('/admin/imports') });
  const { data: integrations } = useQuery({ queryKey: ['sys-int'], queryFn: () => apiFetch<Array<{ id: string; name: string; provider: string; endpoint_url: string; is_active: boolean }>>('/admin/integrations') });

  const uploadCsv = useMutation({
    mutationFn: (dryRun: boolean) => {
      if (!csvFile) throw new Error('Select a CSV file first');
      const fd = new FormData();
      fd.append('file', csvFile);
      return apiFetch<{ dry_run: boolean; valid_rows?: number; imported: number; errors: Array<{ line: number; error: string }> }>(
        `/mdm/import/products?dry_run=${dryRun}`,
        { method: 'POST', body: fd }
      );
    },
    onSuccess: (res) => {
      setErrMsg('');
      setImportMsg(
        res.dry_run
          ? `Dry-run validated: ${res.valid_rows ?? 0} valid rows, ${res.errors.length} errors.`
          : `Imported ${res.imported} products (${res.errors.length} errors).`
      );
      qc.invalidateQueries({ queryKey: ['mdm-products'] });
      qc.invalidateQueries({ queryKey: ['sys-imports'] });
    },
    onError: (e: Error) => setErrMsg(e.message),
  });

  const addIntegration = useMutation({
    mutationFn: () =>
      apiFetch('/admin/integrations', {
        method: 'POST',
        body: JSON.stringify({ name: intName, provider: intProvider, endpoint_url: intUrl }),
      }),
    onSuccess: () => {
      setErrMsg('');
      setIntName('');
      qc.invalidateQueries({ queryKey: ['sys-int'] });
    },
    onError: (e: Error) => setErrMsg(e.message),
  });

  const triggerBackup = useMutation({
    mutationFn: () => apiFetch<{ message: string }>('/admin/backups/trigger', { method: 'POST' }),
    onSuccess: (d) => setBackupMsg(d.message),
  });

  const verifyChain = useMutation({
    mutationFn: () => apiFetch<{ valid: boolean; checked_entries: number; total_entries: number }>('/admin/audit-logs/verify', { method: 'POST' }),
    onSuccess: (d) => setChainMsg(`SHA-256 Chain ${d.valid ? 'VALID' : 'BROKEN'} (${d.checked_entries} hashed / ${d.total_entries} total entries)`),
  });

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={Settings}
          title={t('title')}
          description={t('desc')}
          actions={
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" onClick={() => verifyChain.mutate()}>
                Verify Audit Hash Chain
              </Button>
              <Button onClick={() => triggerBackup.mutate()}>
                <Database /> {t('backupBtn')}
              </Button>
            </div>
          }
        />

        {errMsg && <Alert tone="danger">{errMsg}</Alert>}
        {backupMsg && <Alert tone="success">{backupMsg}</Alert>}
        {chainMsg && <Alert tone="info">{chainMsg}</Alert>}
        {importMsg && <Alert tone="info">{importMsg}</Alert>}

        <Card className="p-4">
          <h2 className="mb-2.5 text-sm font-semibold">{t('seqTitle')}</h2>
          <div className="flex flex-wrap gap-2 text-xs">
            {seqs?.map((s) => (
              <span key={`${s.doc_type}-${s.seq_year}`} className="rounded-md border bg-muted/30 px-2.5 py-1 font-mono">
                {s.prefix}-{s.seq_year}: <strong>{s.current_value}</strong>
              </span>
            ))}
          </div>
        </Card>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">{t('auditTitle')}</h2>
          <DataTable columns={auditCols} data={logs || []} />
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card className="p-4 space-y-3">
            <h2 className="text-sm font-semibold">Data Import Jobs ({imports?.length || 0})</h2>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <input
                type="file"
                accept=".csv,text/csv"
                onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
                className="text-xs file:mr-2 file:rounded file:border-0 file:bg-muted file:px-2.5 file:py-1 file:text-xs"
              />
              <Button size="sm" variant="outline" disabled={!csvFile || uploadCsv.isPending} onClick={() => uploadCsv.mutate(true)}>
                Dry-Run CSV
              </Button>
              <Button size="sm" disabled={!csvFile || uploadCsv.isPending} onClick={() => uploadCsv.mutate(false)}>
                Import Products
              </Button>
            </div>
            <div className="space-y-1.5 text-xs">
              {imports?.map((im) => (
                <div key={im.id} className="flex justify-between rounded border px-2.5 py-1.5">
                  <span>{im.entity_type} — {im.file_name}</span>
                  <span>{im.success_rows}/{im.total_rows} ok ({im.error_rows} err)</span>
                </div>
              ))}
              {!imports?.length && <p className="text-muted-foreground">No import batches recorded yet.</p>}
            </div>
          </Card>
          <Card className="p-4 space-y-3">
            <h2 className="text-sm font-semibold">Configured Integrations ({integrations?.length || 0})</h2>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                addIntegration.mutate();
              }}
              className="grid gap-2 sm:grid-cols-4"
            >
              <Input value={intName} onChange={(e) => setIntName(e.target.value)} placeholder="Name" required />
              <Input value={intProvider} onChange={(e) => setIntProvider(e.target.value)} placeholder="Provider" required />
              <Input value={intUrl} onChange={(e) => setIntUrl(e.target.value)} placeholder="Endpoint URL" required />
              <Button type="submit" size="sm">+ Integration</Button>
            </form>
            <div className="space-y-1.5 text-xs">
              {integrations?.map((ep) => (
                <div key={ep.id} className="flex justify-between rounded border px-2.5 py-1.5">
                  <span>{ep.name} ({ep.provider})</span>
                  <Badge tone={ep.is_active ? 'success' : 'default'}>{ep.is_active ? 'ACTIVE' : 'OFF'}</Badge>
                </div>
              ))}
              {!integrations?.length && <p className="text-muted-foreground">No webhook/external endpoints configured yet.</p>}
            </div>
          </Card>
        </div>
      </div>
    </ErpShell>
  );
}
