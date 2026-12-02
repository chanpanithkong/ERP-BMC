'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, CheckSquare, Inbox, X } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useState } from 'react';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, PageHeader } from '@/components/ui/primitives';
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
  const t = useTranslations('pages.approvals');
  const tCommon = useTranslations('common');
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
        <PageHeader icon={CheckSquare} title={t('title')} description={t('desc')} />

        {err && <Alert tone="danger">{err}</Alert>}

        <div className="space-y-3">
          {!pending || pending.length === 0 ? (
            <Card className="grid place-items-center gap-2 py-14 text-center">
              <span className="grid size-11 place-items-center rounded-full bg-muted text-muted-foreground">
                <Inbox className="size-5" />
              </span>
              <p className="font-medium">{t('emptyTitle')}</p>
              <p className="text-xs text-muted-foreground">{t('emptyDesc')}</p>
            </Card>
          ) : (
            pending.map((item) => (
              <Card key={item.id} className="flex flex-wrap items-center justify-between gap-4 p-4">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-sm font-semibold">{item.document_no}</span>
                    <Badge tone="warning">{item.document_type}</Badge>
                  </div>
                  <div className="mt-1 text-xs text-muted-foreground tabular">
                    {tCommon('amount')}: ${Number(item.amount_base).toFixed(2)} · {t('requiredRole')}: {item.required_role_code}
                  </div>
                </div>
                <div className="flex gap-2">
                  <Button size="sm" variant="success" onClick={() => decide.mutate({ id: item.id, decision: 'APPROVE' })}>
                    <Check /> {tCommon('approve')}
                  </Button>
                  <Button size="sm" variant="destructive" onClick={() => decide.mutate({ id: item.id, decision: 'REJECT' })}>
                    <X /> {tCommon('reject')}
                  </Button>
                </div>
              </Card>
            ))
          )}
        </div>
      </div>
    </ErpShell>
  );
}
