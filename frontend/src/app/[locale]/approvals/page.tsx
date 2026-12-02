'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, X } from 'lucide-react';
import { useState } from 'react';
import { ErpShell } from '@/components/ErpShell';
import { apiFetch } from '@/lib/api';

interface PendingApproval {
  id: string;
  document_type: string;
  document_no: string;
  amount_base: string;
  required_role_code: string;
  submitted_by: string;
  status: string;
}

export default function ApprovalsPage() {
  const qc = useQueryClient();
  const [err, setErr] = useState('');
  const { data: pending } = useQuery({
    queryKey: ['apr-pending'],
    queryFn: () => apiFetch<PendingApproval[]>('/approvals/pending'),
  });

  const decide = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: 'APPROVE' | 'REJECT' }) =>
      apiFetch(`/approvals/${id}/decide`, {
        method: 'POST',
        body: JSON.stringify({ decision, notes: decision === 'REJECT' ? 'Rejected after review' : 'Approved' }),
      }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['apr-pending'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  return (
    <ErpShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-bold">Approval Workflows & Segregation of Duties (M21)</h1>
          <p className="text-xs text-muted-foreground">BR-026 Strictly Enforced: Creator cannot self-approve any document</p>
        </div>

        {err && <div className="rounded border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-700">{err}</div>}

        <div className="space-y-3">
          {!pending || pending.length === 0 ? (
            <div className="rounded-xl border border-border bg-card p-8 text-center text-xs text-muted-foreground">
              No pending approvals in queue.
            </div>
          ) : (
            pending.map((item) => (
              <div key={item.id} className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-border bg-card p-4 text-xs">
                <div>
                  <div className="font-bold">
                    {item.document_type} — {item.document_no}
                  </div>
                  <div className="text-muted-foreground">
                    Amount: ${Number(item.amount_base).toFixed(2)} • Required Role: {item.required_role_code}
                  </div>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={() => decide.mutate({ id: item.id, decision: 'APPROVE' })}
                    className="flex items-center gap-1 rounded bg-emerald-600 px-3 py-1.5 font-semibold text-white"
                  >
                    <Check className="h-3.5 w-3.5" /> Approve
                  </button>
                  <button
                    onClick={() => decide.mutate({ id: item.id, decision: 'REJECT' })}
                    className="flex items-center gap-1 rounded bg-red-600 px-3 py-1.5 font-semibold text-white"
                  >
                    <X className="h-3.5 w-3.5" /> Reject
                  </button>
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </ErpShell>
  );
}
