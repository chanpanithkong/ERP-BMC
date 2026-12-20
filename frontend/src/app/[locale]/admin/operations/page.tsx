'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Database, Download, HardDrive, RefreshCw } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { apiFetch, downloadAuthenticatedFile } from '@/lib/api';

interface BackupRow {
  id: string;
  storage_uri: string;
  size_bytes: number;
  status: string;
  created_at: string;
}

export default function AdminOperationsPage() {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: backups = [], isLoading, refetch } = useQuery({
    queryKey: ['adm-backups-ops'],
    queryFn: () => apiFetch<BackupRow[]>('/admin/backups'),
  });

  const { data: health } = useQuery({
    queryKey: ['adm-health-ops'],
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

  const triggerBackup = useMutation({
    mutationFn: () => apiFetch<{ message: string }>('/admin/backups/trigger', { method: 'POST' }),
    onSuccess: (d) => {
      setErr('');
      setMsg(d.message || 'Backup triggered cleanly.');
      qc.invalidateQueries({ queryKey: ['adm-backups-ops'] });
      qc.invalidateQueries({ queryKey: ['adm-health-ops'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const columns: ColumnDef<BackupRow>[] = [
    { accessorKey: 'created_at', header: 'Timestamp' },
    { accessorKey: 'storage_uri', header: 'Archive URI', cell: ({ row }) => <span className="font-mono text-xs">{row.original.storage_uri}</span> },
    { accessorKey: 'size_bytes', header: 'Size (Bytes)', cell: ({ row }) => <span className="tabular">{row.original.size_bytes.toLocaleString()}</span> },
    { accessorKey: 'status', header: 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={HardDrive}
          title={isKm ? 'ប្រតិបត្តិការប្រព័ន្ធ និងការបម្រុងទុក (UI-ADM-05)' : 'System Operations & Backups (UI-ADM-05)'}
          description="Monitor PostgreSQL, Redis, MinIO & pg_backup health telemetry and trigger on-demand gzip snapshots"
          actions={
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" onClick={() => refetch()}>
                <RefreshCw className="size-3.5" />
                Refresh
              </Button>
              <Button variant="outline" size="sm" onClick={() => downloadAuthenticatedFile('/admin/backups/export', 'erp_backup.json.gz')}>
                <Download className="size-3.5" />
                Export Gzip
              </Button>
              <Button size="sm" onClick={() => triggerBackup.mutate()} disabled={triggerBackup.isPending}>
                <Database className="size-3.5" />
                Trigger PG Backup
              </Button>
            </div>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        {health && (
          <Card className="flex flex-wrap items-center gap-3 p-4">
            <Badge tone="success">DB: {health.database}</Badge>
            <Badge tone="success">Redis: {health.redis}</Badge>
            <Badge tone={health.minio === 'UP' ? 'success' : 'warning'}>MinIO: {health.minio}</Badge>
            <Badge tone={health.pg_backup?.status === 'UP' ? 'success' : 'warning'}>
              pg_backup: {health.pg_backup?.status} ({health.pg_backup?.archive_count} files)
            </Badge>
            <Badge tone="primary">ORM Tables: {health.registered_tables}</Badge>
          </Card>
        )}

        {isLoading ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">Loading backup history...</Card>
        ) : (
          <DataTable columns={columns} data={backups} />
        )}
      </div>
    </ErpShell>
  );
}
