'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { CheckSquare, Plus, Trash2 } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, Modal, PageHeader, Select } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface RuleRow {
  id: string;
  document_type: string;
  step_order: number;
  min_amount_base: string;
  approver_role_code: string;
}

interface DelegationRow {
  id: string;
  delegator_user_id: string;
  delegate_user_id: string;
  start_date: string;
  end_date: string;
  is_active: boolean;
}

const DOC_TYPES = ['PURCHASE_ORDER', 'EXPENSE_CLAIM', 'SALES_QUOTATION', 'JOURNAL_ENTRY', 'PAYROLL_RUN', 'LEAVE_REQUEST'];

export default function ApprovalSetupPage() {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [docType, setDocType] = useState('PURCHASE_ORDER');
  const [stepOrder, setStepOrder] = useState('1');
  const [minAmount, setMinAmount] = useState('1000.0000');
  const [approverRole, setApproverRole] = useState('FINANCE_MANAGER');

  const [delegatorId, setDelegatorId] = useState('');
  const [delegateId, setDelegateId] = useState('');
  const [startDate, setStartDate] = useState(new Date().toISOString().slice(0, 10));
  const [endDate, setEndDate] = useState(new Date(Date.now() + 14 * 86400_000).toISOString().slice(0, 10));
  const [ruleModalOpen, setRuleModalOpen] = useState(false);
  const [delModalOpen, setDelModalOpen] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: rules = [] } = useQuery({
    queryKey: ['wf-rules-setup'],
    queryFn: () => apiFetch<RuleRow[]>('/workflow/rules'),
  });
  const { data: rawDel } = useQuery({
    queryKey: ['wf-del-setup'],
    queryFn: () => apiFetch<DelegationRow[] | { items: DelegationRow[] }>('/workflow/delegations'),
  });
  const delegations: DelegationRow[] = Array.isArray(rawDel) ? rawDel : rawDel?.items || [];

  const { data: roles = [] } = useQuery({
    queryKey: ['iam-roles-wf'],
    queryFn: () => apiFetch<Array<{ code: string; scope: string }>>('/iam/roles'),
  });
  const { data: users = [] } = useQuery({
    queryKey: ['iam-users-wf'],
    queryFn: () => apiFetch<Array<{ id: string; username: string; full_name_en: string }>>('/iam/users'),
  });

  const createRule = useMutation({
    mutationFn: () =>
      apiFetch('/workflow/rules', {
        method: 'POST',
        body: JSON.stringify({
          document_type: docType,
          step_order: Number(stepOrder || 1),
          min_amount_base: minAmount,
          approver_role_code: approverRole,
        }),
      }),
    onSuccess: () => {
      setErr('');
      setMsg(`Approval rule created for ${docType} (${approverRole}).`);
      qc.invalidateQueries({ queryKey: ['wf-rules-setup'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const deleteRule = useMutation({
    mutationFn: (id: string) => apiFetch(`/workflow/rules/${id}`, { method: 'DELETE' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['wf-rules-setup'] }),
  });

  const createDelegation = useMutation({
    mutationFn: () =>
      apiFetch('/workflow/delegations', {
        method: 'POST',
        body: JSON.stringify({
          delegator_user_id: delegatorId || users[0]?.id,
          delegate_user_id: delegateId || users[1]?.id || users[0]?.id,
          start_date: startDate,
          end_date: endDate,
          is_active: true,
        }),
      }),
    onSuccess: () => {
      setErr('');
      setMsg('Approval delegation created.');
      qc.invalidateQueries({ queryKey: ['wf-del-setup'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const ruleCols: ColumnDef<RuleRow>[] = [
    { accessorKey: 'document_type', header: 'Document Type', cell: ({ row }) => <Badge tone="primary">{row.original.document_type}</Badge> },
    { accessorKey: 'step_order', header: 'Step Order' },
    { accessorKey: 'min_amount_base', header: 'Min Amount ($)', cell: ({ row }) => <span className="tabular">${Number(row.original.min_amount_base).toFixed(2)}</span> },
    { accessorKey: 'approver_role_code', header: 'Approver Role' },
    {
      id: 'act',
      header: 'Actions',
      cell: ({ row }) => (
        <Button size="xs" variant="destructive" onClick={() => deleteRule.mutate(row.original.id)}>
          <Trash2 className="size-3" />
          Delete
        </Button>
      ),
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={CheckSquare}
          title={isKm ? 'ការកំណត់ក្បួនអនុម័ត និងការផ្ទេរសិទ្ធិ (UI-WF-02)' : 'Workflow Rules & Delegations (UI-WF-02)'}
          description="Configure multi-tier amount-threshold approval chains and out-of-office approval delegations"
          actions={
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" onClick={() => setDelModalOpen(true)}>
                <Plus className="size-3.5" /> New Delegation ({delegations.length})
              </Button>
              <Button size="sm" onClick={() => setRuleModalOpen(true)}>
                <Plus className="size-3.5" /> Add Approval Rule
              </Button>
            </div>
          }
        />
        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Modal open={ruleModalOpen} onClose={() => setRuleModalOpen(false)} title="Add Approval Rule" size="md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createRule.mutate(undefined, { onSuccess: () => setRuleModalOpen(false) });
            }}
            className="grid gap-3 md:grid-cols-2"
          >
            <div className="space-y-1">
              <label className="text-xs text-muted-foreground">Document Type *</label>
              <Select value={docType} onChange={setDocType} searchable={false} options={DOC_TYPES.map((d) => ({ value: d, label: d }))} />
            </div>
            <div className="space-y-1">
              <label className="text-xs text-muted-foreground">Approver Role *</label>
              <Select
                value={approverRole}
                onChange={setApproverRole}
                options={roles.map((r) => ({ value: r.code, label: `${r.code} (${r.scope})` }))}
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs text-muted-foreground">Step Order *</label>
              <Input type="number" min="1" value={stepOrder} onChange={(e) => setStepOrder(e.target.value)} />
            </div>
            <div className="space-y-1">
              <label className="text-xs text-muted-foreground">Threshold Amount (USD) *</label>
              <Input type="number" step="any" value={minAmount} onChange={(e) => setMinAmount(e.target.value)} />
            </div>
            <div className="flex justify-end gap-2 border-t border-border pt-4 md:col-span-2">
              <Button type="button" variant="outline" onClick={() => setRuleModalOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={createRule.isPending}>
                <Plus className="size-3.5" /> Save Approval Rule
              </Button>
            </div>
          </form>
        </Modal>

        <Modal open={delModalOpen} onClose={() => setDelModalOpen(false)} title="Create Out-of-Office Delegation" size="md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createDelegation.mutate(undefined, { onSuccess: () => setDelModalOpen(false) });
            }}
            className="grid gap-3 md:grid-cols-2"
          >
            <div className="space-y-1">
              <label className="text-xs text-muted-foreground">From User (Delegator)</label>
              <Select
                value={delegatorId || users[0]?.id || ''}
                onChange={setDelegatorId}
                options={users.map((u) => ({ value: u.id, label: `${u.username} — ${u.full_name_en}` }))}
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs text-muted-foreground">To User (Delegate)</label>
              <Select
                value={delegateId || users[1]?.id || users[0]?.id || ''}
                onChange={setDelegateId}
                options={users.map((u) => ({ value: u.id, label: `${u.username} — ${u.full_name_en}` }))}
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs text-muted-foreground">Start Date *</label>
              <Input type="date" required value={startDate} onChange={(e) => setStartDate(e.target.value)} />
            </div>
            <div className="space-y-1">
              <label className="text-xs text-muted-foreground">End Date *</label>
              <Input type="date" required value={endDate} onChange={(e) => setEndDate(e.target.value)} />
            </div>
            <div className="flex justify-end gap-2 border-t border-border pt-4 md:col-span-2">
              <Button type="button" variant="outline" onClick={() => setDelModalOpen(false)}>Cancel</Button>
              <Button type="submit" disabled={createDelegation.isPending}>
                <Plus className="size-3.5" /> Save Delegation ({delegations.length} active/total)
              </Button>
            </div>
          </form>
        </Modal>

        <DataTable columns={ruleCols} data={rules} />
      </div>
    </ErpShell>
  );
}
