'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Briefcase, Cpu, Factory, Landmark } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, Input, PageHeader, StatCard, StatusBadge } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface WorkOrderRow {
  id: string;
  doc_no: string;
  planned_qty: string;
  completed_qty: string;
  status: string;
}

interface ProjectRow {
  id: string;
  project_code: string;
  name_en: string;
  budget_base: string;
  status: string;
}

export default function EnterpriseOptionalPage() {
  const t = useTranslations('pages.enterprise');
  const qc = useQueryClient();
  const [prjName, setPrjName] = useState('');
  const [prjBudget, setPrjBudget] = useState('5000.0000');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: workOrders } = useQuery({ queryKey: ['mfg-wo'], queryFn: () => apiFetch<WorkOrderRow[]>('/mfg/work-orders') });
  const { data: projects } = useQuery({ queryKey: ['prj-list'], queryFn: () => apiFetch<ProjectRow[]>('/projects') });
  const { data: assets } = useQuery({ queryKey: ['fam-list'], queryFn: () => apiFetch<Array<{ id: string }>>('/fixed-assets') });

  const createProject = useMutation({
    mutationFn: () =>
      apiFetch<{ project_code: string }>('/projects', {
        method: 'POST',
        body: JSON.stringify({
          name_en: prjName,
          budget_base: prjBudget,
          start_date: new Date().toISOString().slice(0, 10),
        }),
      }),
    onSuccess: (d) => {
      setErr('');
      setPrjName('');
      setMsg(`Project ${d.project_code} created.`);
      qc.invalidateQueries({ queryKey: ['prj-list'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const completeWo = useMutation({
    mutationFn: (id: string) => apiFetch(`/mfg/work-orders/${id}/complete`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      setMsg('Work Order completed and WIP cost absorbed.');
      qc.invalidateQueries({ queryKey: ['mfg-wo'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader icon={Cpu} title={t('title')} description={t('desc')} />
        {err && <Alert tone="danger">{err}</Alert>}
        {msg && <Alert tone="success">{msg}</Alert>}

        <div className="grid gap-4 md:grid-cols-3">
          <StatCard icon={Factory} label={t('mfgTitle')} value={workOrders?.length || 0} hint={t('mfgCount')} tone="default" />
          <StatCard icon={Briefcase} label={t('prjTitle')} value={projects?.length || 0} hint={t('prjCount')} tone="info" />
          <StatCard icon={Landmark} label={t('famTitle')} value={assets?.length || 0} hint={t('famCount')} tone="gold" />
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card className="p-4 space-y-3">
            <h2 className="text-sm font-semibold">{t('mfgTitle')}</h2>
            <DataTable
              columns={[
                { accessorKey: 'doc_no', header: 'WO No' },
                { accessorKey: 'planned_qty', header: 'Planned Qty' },
                { accessorKey: 'completed_qty', header: 'Completed Qty' },
                { accessorKey: 'status', header: 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
                {
                  id: 'act',
                  header: 'Action',
                  cell: ({ row }) =>
                    row.original.status !== 'COMPLETED' ? (
                      <Button size="sm" variant="outline" onClick={() => completeWo.mutate(row.original.id)}>Complete</Button>
                    ) : null,
                },
              ]}
              data={workOrders || []}
            />
          </Card>

          <Card className="p-4 space-y-3">
            <h2 className="text-sm font-semibold">{t('prjTitle')}</h2>
            <div className="grid gap-2 sm:grid-cols-3">
              <Input value={prjName} onChange={(e) => setPrjName(e.target.value)} placeholder="Project Name" />
              <Input value={prjBudget} onChange={(e) => setPrjBudget(e.target.value)} placeholder="Budget ($)" />
              <Button onClick={() => createProject.mutate()} disabled={!prjName || createProject.isPending}>+ Add Project</Button>
            </div>
            <DataTable
              columns={[
                { accessorKey: 'project_code', header: 'Code' },
                { accessorKey: 'name_en', header: 'Project Name' },
                { accessorKey: 'budget_base', header: 'Budget ($)' },
                { accessorKey: 'status', header: 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
              ]}
              data={projects || []}
            />
          </Card>
        </div>
      </div>
    </ErpShell>
  );
}
