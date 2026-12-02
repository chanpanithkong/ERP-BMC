'use client';

import { useMutation, useQuery } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Database } from 'lucide-react';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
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
  { accessorKey: 'action', header: 'Action' },
  { accessorKey: 'ip_address', header: 'IP Address' },
];

export default function AdminPage() {
  const [backupMsg, setBackupMsg] = useState('');
  const { data: logs } = useQuery({ queryKey: ['sys-audit'], queryFn: () => apiFetch<AuditRow[]>('/admin/audit-logs') });
  const { data: seqs } = useQuery({ queryKey: ['sys-seq'], queryFn: () => apiFetch<Array<{ doc_type: string; prefix: string; seq_year: number; current_value: number }>>('/admin/sequences') });

  const triggerBackup = useMutation({
    mutationFn: () => apiFetch<{ message: string }>('/admin/backups/trigger', { method: 'POST' }),
    onSuccess: (d) => setBackupMsg(d.message),
  });

  return (
    <ErpShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold">System Administration & Immutable Audit Logs (M24)</h1>
            <p className="text-xs text-muted-foreground">Document Sequences, RBAC, Append-Only Audit Trail & Encrypted Backups</p>
          </div>
          <button
            onClick={() => triggerBackup.mutate()}
            className="flex items-center gap-1.5 rounded bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground"
          >
            <Database className="h-3.5 w-3.5" /> Trigger Encrypted pg_dump Backup
          </button>
        </div>

        {backupMsg && <div className="rounded border border-emerald-300 bg-emerald-50 px-3 py-2 text-xs text-emerald-800">{backupMsg}</div>}

        <div className="rounded-xl border border-border bg-card p-4">
          <h2 className="mb-2 text-sm font-semibold">Document Numbering Sequences (BR-002)</h2>
          <div className="flex flex-wrap gap-2 text-xs">
            {seqs?.map((s) => (
              <span key={`${s.doc_type}-${s.seq_year}`} className="rounded border border-border px-2.5 py-1">
                {s.prefix}-{s.seq_year}: <strong>{s.current_value}</strong>
              </span>
            ))}
          </div>
        </div>

        <div className="space-y-2">
          <h2 className="text-sm font-semibold">Immutable Security & Transaction Audit Log (BR-025)</h2>
          <DataTable columns={auditCols} data={logs || []} />
        </div>
      </div>
    </ErpShell>
  );
}
