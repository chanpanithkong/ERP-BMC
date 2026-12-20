'use client';

import { useMutation, useQuery } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { RefreshCw, ShieldCheck } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, PageHeader } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface AuditRow {
  id: string;
  created_at: string;
  entity_type: string;
  action: string;
  actor_id: string | null;
  ip_address: string | null;
  current_hash: string;
}

export default function AuditLogPage() {
  const isKm = useLocale() === 'km';
  const [chainMsg, setChainMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: logs = [], isLoading, refetch } = useQuery({
    queryKey: ['iam-audit-logs-full'],
    queryFn: () => apiFetch<AuditRow[]>('/admin/audit-logs'),
  });

  const verifyChain = useMutation({
    mutationFn: () => apiFetch<{ status: string; verified_count: number }>('/iam/audit-logs/verify', { method: 'POST' }),
    onSuccess: (res) => {
      setErr('');
      setChainMsg(`SHA-256 Hash Chain Integrity: ${res.status} (${res.verified_count} immutable entries verified).`);
    },
    onError: (e: Error) => setErr(e.message),
  });

  const columns: ColumnDef<AuditRow>[] = [
    { accessorKey: 'created_at', header: 'Timestamp' },
    { accessorKey: 'entity_type', header: 'Entity' },
    { accessorKey: 'action', header: 'Action', cell: ({ row }) => <Badge tone="primary">{row.original.action}</Badge> },
    { accessorKey: 'ip_address', header: 'IP Address' },
    {
      accessorKey: 'current_hash',
      header: 'SHA-256 Digest',
      cell: ({ row }) => <span className="font-mono text-xs text-muted-foreground">{(row.original.current_hash || '').slice(0, 16)}…</span>,
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={ShieldCheck}
          title={isKm ? 'កំណត់ត្រាសវនកម្មប្រព័ន្ធ (UI-IAM-05)' : 'Audit Log & Integrity Chain (UI-IAM-05)'}
          description="Immutable SHA-256 hash-chained audit trail across all security, financial, and master-data events"
          actions={
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={() => refetch()}>
                <RefreshCw className="size-3.5" />
                Refresh
              </Button>
              <Button size="sm" onClick={() => verifyChain.mutate()} disabled={verifyChain.isPending}>
                <ShieldCheck className="size-3.5" />
                {verifyChain.isPending ? 'Verifying...' : 'Verify Hash Chain'}
              </Button>
            </div>
          }
        />

        {chainMsg && <Alert tone="success">{chainMsg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        {isLoading ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">Loading audit logs...</Card>
        ) : (
          <DataTable columns={columns} data={logs} />
        )}
      </div>
    </ErpShell>
  );
}
