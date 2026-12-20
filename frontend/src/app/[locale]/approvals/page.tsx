'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Check, CheckSquare, Inbox, Plus, X } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, Modal, NativeSelect, PageHeader } from '@/components/ui/primitives';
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
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [err, setErr] = useState('');
  const [ruleDocType, setRuleDocType] = useState('PURCHASE_ORDER');
  const [ruleStep, setRuleStep] = useState('1');
  const [ruleMinAmt, setRuleMinAmt] = useState('1000.0000');
  const [ruleRole, setRuleRole] = useState('FINANCE_MANAGER');
  const [ruleModalOpen, setRuleModalOpen] = useState(false);

  const createRule = useMutation({
    mutationFn: () =>
      apiFetch('/workflow/rules', {
        method: 'POST',
        body: JSON.stringify({
          document_type: ruleDocType,
          step_order: Number(ruleStep) || 1,
          min_amount_base: ruleMinAmt,
          approver_role_code: ruleRole,
        }),
      }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['wf-rules'] });
    },
    onError: (e: Error) => setErr(e.message),
  });
  const { data: pending } = useQuery({
    queryKey: ['apr-pending'],
    queryFn: () => apiFetch<PendingApproval[]>('/approvals/pending'),
  });
  const { data: rules } = useQuery({
    queryKey: ['wf-rules'],
    queryFn: () => apiFetch<Array<{ id: string; document_type: string; step_order: number; min_amount_base: string; approver_role_code: string }>>('/workflow/rules'),
  });
  const { data: delegations } = useQuery({
    queryKey: ['wf-delegations'],
    queryFn: () => apiFetch<Array<{ id: string; start_date: string; end_date: string; is_active: boolean }>>('/workflow/delegations'),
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

        <Modal
          open={ruleModalOpen}
          onClose={() => setRuleModalOpen(false)}
          title={isKm ? 'បន្ថែមច្បាប់អនុម័តតាមលំដាប់' : 'Add Approval Matrix Rule'}
          size="md"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createRule.mutate(undefined, { onSuccess: () => setRuleModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">Document Type</label>
              <NativeSelect value={ruleDocType} onChange={(e) => setRuleDocType(e.target.value)}>
                <option value="PURCHASE_ORDER">PURCHASE_ORDER</option>
                <option value="SALES_ORDER">SALES_ORDER</option>
                <option value="EXPENSE_CLAIM">EXPENSE_CLAIM</option>
                <option value="PAYROLL_RUN">PAYROLL_RUN</option>
              </NativeSelect>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ជំហាន' : 'Step Order'}</label>
                <Input value={ruleStep} onChange={(e) => setRuleStep(e.target.value)} placeholder={isKm ? 'ជំហាន' : 'Step'} />
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{isKm ? 'អប្បបរមា ($)' : 'Min Amount ($)'}</label>
                <Input value={ruleMinAmt} onChange={(e) => setRuleMinAmt(e.target.value)} placeholder={isKm ? 'អប្បបរមា ($)' : 'Min ($)'} />
              </div>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">Approver Role</label>
              <NativeSelect value={ruleRole} onChange={(e) => setRuleRole(e.target.value)}>
                <option value="BRANCH_MANAGER">BRANCH_MANAGER</option>
                <option value="FINANCE_MANAGER">FINANCE_MANAGER</option>
                <option value="GENERAL_MANAGER">GENERAL_MANAGER</option>
                <option value="BUSINESS_OWNER">BUSINESS_OWNER</option>
                <option value="APPROVER">APPROVER</option>
              </NativeSelect>
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setRuleModalOpen(false)}>Cancel</Button>
              <Button type="submit">{isKm ? '+ បន្ថែមច្បាប់' : '+ Add Rule'}</Button>
            </div>
          </form>
        </Modal>

        <div className="grid gap-4 lg:grid-cols-2">
          <Card className="p-4 space-y-3 text-xs">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold khmer-safe">
                {isKm ? `ច្បាប់អនុម័តតាមលំដាប់ (${rules?.length || 0})` : `Approval Matrix Rules (${rules?.length || 0})`}
              </h2>
              <Button size="sm" variant="outline" onClick={() => setRuleModalOpen(true)}>
                <Plus className="size-3.5" /> {isKm ? '+ បន្ថែមច្បាប់' : '+ Add Rule'}
              </Button>
            </div>
            {rules?.length ? (
              rules.map((r) => (
                <div key={r.id} className="flex justify-between rounded border px-2.5 py-1.5">
                  <span>{r.document_type} (Step {r.step_order})</span>
                  <span>&ge; ${Number(r.min_amount_base).toFixed(2)} &rarr; {r.approver_role_code}</span>
                </div>
              ))
            ) : (
              <p className="text-muted-foreground khmer-safe">
                {isKm ? 'ប្រព័ន្ធប្រើការបែងចែកភារកិច្ច SoD លំនាំដើម។' : 'Default single-step SoD role routing active.'}
              </p>
            )}
          </Card>
          <Card className="p-4 space-y-2 text-xs">
            <h2 className="text-sm font-semibold khmer-safe">
              {isKm ? `ការប្រគល់សិទ្ធិជំនួសសកម្ម (${delegations?.length || 0})` : `Active Delegations (${delegations?.length || 0})`}
            </h2>
            {delegations?.length ? (
              delegations.map((d) => (
                <div key={d.id} className="flex justify-between rounded border px-2.5 py-1.5">
                  <span>{d.start_date} &rarr; {d.end_date}</span>
                  <Badge tone={d.is_active ? 'success' : 'default'}>{d.is_active ? 'ACTIVE' : 'EXPIRED'}</Badge>
                </div>
              ))
            ) : (
              <p className="text-muted-foreground">No approval delegations configured.</p>
            )}
          </Card>
        </div>
      </div>
    </ErpShell>
  );
}
