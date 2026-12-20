'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Database, Download, HardDrive, Plus, Settings } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, Modal, PageHeader, Select } from '@/components/ui/primitives';
import { apiFetch, downloadAuthenticatedFile } from '@/lib/api';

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
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [backupMsg, setBackupMsg] = useState('');
  const [chainMsg, setChainMsg] = useState('');
  const [importMsg, setImportMsg] = useState('');
  const [errMsg, setErrMsg] = useState('');
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [intName, setIntName] = useState('');
  const [intProvider, setIntProvider] = useState('WEBHOOK');
  const [intUrl, setIntUrl] = useState('https://hooks.ictbmc.com/erp-events');
  const [intModalOpen, setIntModalOpen] = useState(false);
  const { data: logs } = useQuery({ queryKey: ['sys-audit'], queryFn: () => apiFetch<AuditRow[]>('/admin/audit-logs') });
  const { data: seqs } = useQuery({ queryKey: ['sys-seq'], queryFn: () => apiFetch<Array<{ doc_type: string; prefix: string; seq_year: number; current_value: number }>>('/admin/sequences') });
  const { data: imports } = useQuery({ queryKey: ['sys-imports'], queryFn: () => apiFetch<Array<{ id: string; entity_type: string; file_name: string; status: string; total_rows: number; success_rows: number; error_rows: number }>>('/admin/imports') });
  const { data: integrations } = useQuery({ queryKey: ['sys-int'], queryFn: () => apiFetch<Array<{ id: string; name: string; provider: string; endpoint_url: string; is_active: boolean }>>('/admin/integrations') });
  const { data: sysHealth, refetch: refetchHealth } = useQuery({
    queryKey: ['sys-health-status'],
    queryFn: () =>
      apiFetch<{
        status: string;
        database: string;
        redis: string;
        minio: string;
        registered_tables: number;
        pg_backup: { status: string; archive_count: number; latest_file: string | null; latest_size_bytes: number };
      }>('/system/health'),
  });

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
    onSuccess: (d) => {
      setBackupMsg(d.message);
      refetchHealth();
    },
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
                {isKm ? 'ផ្ទៀងផ្ទាត់ខ្សែសង្វាក់សវនកម្ម SHA-256' : 'Verify Audit Hash Chain'}
              </Button>
              <Button
                variant="outline"
                onClick={() =>
                  downloadAuthenticatedFile('/system/backup/export', 'sme_erp_latest.dump.gz').catch((e) =>
                    setErrMsg(e instanceof Error ? e.message : 'Backup download failed')
                  )
                }
              >
                <Download /> {isKm ? 'ទាញយក .dump.gz ចុងក្រោយ' : 'Export Latest .dump.gz'}
              </Button>
              <Button onClick={() => triggerBackup.mutate()} disabled={triggerBackup.isPending}>
                <Database /> {t('backupBtn')}
              </Button>
            </div>
          }
        />

        {sysHealth && (
          <Card className="flex flex-wrap items-center justify-between gap-3 p-4 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <HardDrive className="size-4 text-primary" />
              <span className="font-semibold">Infrastructure & Backup Status:</span>
              <Badge tone={sysHealth.database === 'up' ? 'success' : 'danger'} dot>
                PG: {sysHealth.database.toUpperCase()} ({sysHealth.registered_tables} tables)
              </Badge>
              <Badge tone={sysHealth.minio === 'up' ? 'success' : 'warning'} dot>
                MINIO: {sysHealth.minio.toUpperCase()}
              </Badge>
              <Badge tone={sysHealth.pg_backup.status === 'up' ? 'success' : 'warning'} dot>
                PG_BACKUP: {sysHealth.pg_backup.status.toUpperCase()} ({sysHealth.pg_backup.archive_count} archives)
              </Badge>
            </div>
            {sysHealth.pg_backup.latest_file && (
              <span className="font-mono text-muted-foreground tabular">
                Latest: {sysHealth.pg_backup.latest_file} ({(sysHealth.pg_backup.latest_size_bytes / 1024).toFixed(1)} KB)
              </span>
            )}
          </Card>
        )}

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
            <h2 className="text-sm font-semibold khmer-safe">
              {isKm ? `ការនាំចូលទិន្នន័យ CSV (${imports?.length || 0})` : `Data Import Jobs (${imports?.length || 0})`}
            </h2>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <input
                type="file"
                accept=".csv,text/csv"
                onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
                className="text-xs file:mr-2 file:rounded file:border-0 file:bg-muted file:px-2.5 file:py-1 file:text-xs"
              />
              <Button size="sm" variant="outline" disabled={!csvFile || uploadCsv.isPending} onClick={() => uploadCsv.mutate(true)}>
                {isKm ? 'សាកល្បង CSV' : 'Dry-Run CSV'}
              </Button>
              <Button size="sm" disabled={!csvFile || uploadCsv.isPending} onClick={() => uploadCsv.mutate(false)}>
                {isKm ? 'នាំចូលផលិតផល' : 'Import Products'}
              </Button>
            </div>
            <div className="space-y-1.5 text-xs">
              {imports?.map((im) => (
                <div key={im.id} className="flex justify-between rounded border px-2.5 py-1.5">
                  <span>{im.entity_type} — {im.file_name}</span>
                  <span>{im.success_rows}/{im.total_rows} ok ({im.error_rows} err)</span>
                </div>
              ))}
              {!imports?.length && (
                <p className="text-muted-foreground">
                  {isKm ? 'មិនទាន់មានប្រវត្តិនាំចូលទិន្នន័យនៅឡើយទេ។' : 'No import batches recorded yet.'}
                </p>
              )}
            </div>
          </Card>
          <Card className="p-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold khmer-safe">
                {isKm ? `ការតភ្ជាប់ប្រព័ន្ធខាងក្រៅ (${integrations?.length || 0})` : `Configured Integrations (${integrations?.length || 0})`}
              </h2>
              <Button size="sm" variant="outline" onClick={() => setIntModalOpen(true)}>
                <Plus className="size-3.5" /> + Integration
              </Button>
            </div>
            <Modal
              open={intModalOpen}
              onClose={() => setIntModalOpen(false)}
              title={isKm ? 'បន្ថែមការតភ្ជាប់ប្រព័ន្ធខាងក្រៅ' : 'Configure External Integration'}
              size="md"
            >
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  addIntegration.mutate(undefined, { onSuccess: () => setIntModalOpen(false) });
                }}
                className="space-y-4"
              >
                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-muted-foreground">Integration Name *</label>
                  <Input value={intName} onChange={(e) => setIntName(e.target.value)} placeholder="Name" required />
                </div>
                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-muted-foreground">Provider</label>
                  <Select
                    value={intProvider}
                    onChange={setIntProvider}
                    searchable={false}
                    options={[
                      { value: 'WEBHOOK', label: 'WEBHOOK' },
                      { value: 'CAMINVOICE', label: 'CAMINVOICE (GDT)' },
                      { value: 'BAKONG_KHQR', label: 'BAKONG KHQR (NBC)' },
                      { value: 'TELEGRAM', label: 'TELEGRAM BOT' },
                      { value: 'BIOMETRIC', label: 'BIOMETRIC DEVICE' },
                      { value: 'OIDC_SSO', label: 'OIDC / SSO' },
                    ]}
                  />
                </div>
                <div className="space-y-1.5">
                  <label className="text-xs font-medium text-muted-foreground">Endpoint URL *</label>
                  <Input value={intUrl} onChange={(e) => setIntUrl(e.target.value)} placeholder="Endpoint URL" required />
                </div>
                <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
                  <Button type="button" variant="outline" onClick={() => setIntModalOpen(false)}>Cancel</Button>
                  <Button type="submit">+ Integration</Button>
                </div>
              </form>
            </Modal>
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
