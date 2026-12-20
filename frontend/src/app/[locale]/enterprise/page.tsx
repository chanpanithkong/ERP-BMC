'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Briefcase, Cpu, Factory, Landmark, Plus } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, Modal, NativeSelect, PageHeader, StatCard, StatusBadge } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface WorkOrderRow {
  id: string;
  doc_no: string;
  planned_qty: string;
  completed_qty: string;
  status: string;
}

interface BomRow {
  id: string;
  bom_code: string;
  product_id: string;
  output_qty: string;
}

interface ProjectRow {
  id: string;
  project_code: string;
  name_en: string;
  budget_base: string;
  status: string;
}

interface TimesheetRow {
  id: string;
  project_id: string;
  work_date: string;
  hours: string;
  hourly_bill_rate_base: string;
  is_billable: boolean;
  is_billed: boolean;
}

export default function EnterpriseOptionalPage() {
  const t = useTranslations('pages.enterprise');
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [prjName, setPrjName] = useState('');
  const [prjBudget, setPrjBudget] = useState('5000.0000');
  const [tsProjId, setTsProjId] = useState('');
  const [tsEmpId, setTsEmpId] = useState('');
  const [tsHours, setTsHours] = useState('8.00');
  const [tsRate, setTsRate] = useState('35.0000');
  const [woBomId, setWoBomId] = useState('');
  const [woWhId, setWoWhId] = useState('');
  const [woQty, setWoQty] = useState('1.000000');
  const [woModalOpen, setWoModalOpen] = useState(false);
  const [prjModalOpen, setPrjModalOpen] = useState(false);
  const [tsModalOpen, setTsModalOpen] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: workOrders } = useQuery({ queryKey: ['mfg-wo'], queryFn: () => apiFetch<WorkOrderRow[]>('/mfg/work-orders') });
  const { data: boms } = useQuery({ queryKey: ['mfg-boms'], queryFn: () => apiFetch<BomRow[]>('/mfg/boms') });
  const { data: warehouses } = useQuery({ queryKey: ['wh-list-ent'], queryFn: () => apiFetch<Array<{ id: string; code: string }>>('/warehouse/warehouses') });
  const { data: projects } = useQuery({ queryKey: ['prj-list'], queryFn: () => apiFetch<ProjectRow[]>('/projects') });
  const { data: timesheets } = useQuery({ queryKey: ['prj-ts'], queryFn: () => apiFetch<TimesheetRow[]>('/projects/timesheets') });
  const { data: employees } = useQuery({ queryKey: ['hr-emps-ent'], queryFn: () => apiFetch<Array<{ id: string; emp_code: string; full_name_en: string }>>('/hr/employees') });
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

  const createWo = useMutation({
    mutationFn: () =>
      apiFetch<{ doc_no: string }>('/mfg/work-orders', {
        method: 'POST',
        body: JSON.stringify({
          bom_id: woBomId || boms?.[0]?.id,
          warehouse_id: woWhId || warehouses?.[0]?.id,
          planned_qty: woQty,
          due_date: new Date().toISOString().slice(0, 10),
        }),
      }),
    onSuccess: (d) => {
      setErr('');
      setMsg(`Work Order ${d.doc_no} created (DRAFT).`);
      qc.invalidateQueries({ queryKey: ['mfg-wo'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const startWo = useMutation({
    mutationFn: (id: string) => apiFetch(`/mfg/work-orders/${id}/start`, { method: 'POST' }),
    onSuccess: () => {
      setErr('');
      setMsg('Work Order started (IN_PROGRESS).');
      qc.invalidateQueries({ queryKey: ['mfg-wo'] });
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

  const logTimesheet = useMutation({
    mutationFn: () =>
      apiFetch('/projects/timesheets', {
        method: 'POST',
        body: JSON.stringify({
          project_id: tsProjId || projects?.[0]?.id,
          employee_id: tsEmpId || employees?.[0]?.id,
          work_date: new Date().toISOString().slice(0, 10),
          hours: tsHours,
          hourly_bill_rate_base: tsRate,
          is_billable: true,
        }),
      }),
    onSuccess: () => {
      setErr('');
      setMsg('Project timesheet logged.');
      qc.invalidateQueries({ queryKey: ['prj-ts'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const billProject = useMutation({
    mutationFn: (id: string) => apiFetch<{ doc_no: string; billed_amount_base: string }>(`/projects/${id}/bill`, { method: 'POST' }),
    onSuccess: (d) => {
      setErr('');
      setMsg(`Draft Sales Invoice ${d.doc_no} created ($${d.billed_amount_base}).`);
      qc.invalidateQueries({ queryKey: ['prj-ts'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={Cpu}
          title={t('title')}
          description={t('desc')}
          actions={
            <div className="flex flex-wrap gap-2">
              {!!boms?.length && !!warehouses?.length && (
                <Button variant="outline" onClick={() => setWoModalOpen(true)}>
                  <Plus className="size-4" />
                  {isKm ? 'បង្កើត WO' : 'New Work Order'}
                </Button>
              )}
              <Button variant="outline" onClick={() => setTsModalOpen(true)} disabled={!projects?.length || !employees?.length}>
                <Plus className="size-4" />
                {isKm ? 'កត់ត្រាម៉ោង' : 'Log Timesheet'}
              </Button>
              <Button onClick={() => setPrjModalOpen(true)}>
                <Plus className="size-4" />
                {isKm ? 'បន្ថែមគម្រោង' : 'Add Project'}
              </Button>
            </div>
          }
        />
        {err && <Alert tone="danger">{err}</Alert>}
        {msg && <Alert tone="success">{msg}</Alert>}

        <Modal open={woModalOpen} onClose={() => setWoModalOpen(false)} title={isKm ? 'បង្កើតបញ្ជាផលិតកម្ម (Work Order)' : 'Create Manufacturing Work Order'} size="md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createWo.mutate(undefined, { onSuccess: () => setWoModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">BOM</label>
              <NativeSelect value={woBomId || boms?.[0]?.id || ''} onChange={(e) => setWoBomId(e.target.value)}>
                {(boms || []).map((b) => <option key={b.id} value={b.id}>{b.bom_code}</option>)}
              </NativeSelect>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ឃ្លាំង' : 'Warehouse'}</label>
                <NativeSelect value={woWhId || warehouses?.[0]?.id || ''} onChange={(e) => setWoWhId(e.target.value)}>
                  {(warehouses || []).map((w) => <option key={w.id} value={w.id}>{w.code}</option>)}
                </NativeSelect>
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{isKm ? 'បរិមាណ' : 'Planned Qty'}</label>
                <Input type="number" step="any" value={woQty} onChange={(e) => setWoQty(e.target.value)} required />
              </div>
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setWoModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={createWo.isPending}>
                {isKm ? '+ បង្កើត WO' : '+ New WO'}
              </Button>
            </div>
          </form>
        </Modal>

        <Modal open={prjModalOpen} onClose={() => setPrjModalOpen(false)} title={isKm ? 'បន្ថែមគម្រោង' : 'Add Project'} size="md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createProject.mutate(undefined, { onSuccess: () => setPrjModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ឈ្មោះគម្រោង' : 'Project Name'} *</label>
              <Input value={prjName} onChange={(e) => setPrjName(e.target.value)} placeholder={isKm ? 'ឈ្មោះគម្រោង' : 'Project Name'} required />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ថវិកា ($)' : 'Budget ($)'}</label>
              <Input type="number" step="any" value={prjBudget} onChange={(e) => setPrjBudget(e.target.value)} />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setPrjModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={!prjName || createProject.isPending}>
                {isKm ? '+ បន្ថែមគម្រោង' : '+ Add Project'}
              </Button>
            </div>
          </form>
        </Modal>

        <Modal open={tsModalOpen} onClose={() => setTsModalOpen(false)} title={isKm ? 'កត់ត្រាតារាងម៉ោងការងារ' : 'Log Project Timesheet'} size="md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              logTimesheet.mutate(undefined, { onSuccess: () => setTsModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'គម្រោង' : 'Project'}</label>
              <NativeSelect value={tsProjId || projects?.[0]?.id || ''} onChange={(e) => setTsProjId(e.target.value)}>
                {projects?.map((p) => <option key={p.id} value={p.id}>{p.project_code} — {p.name_en}</option>)}
              </NativeSelect>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'បុគ្គលិក' : 'Employee'}</label>
              <NativeSelect value={tsEmpId || employees?.[0]?.id || ''} onChange={(e) => setTsEmpId(e.target.value)}>
                {employees?.map((e) => <option key={e.id} value={e.id}>{e.emp_code} — {e.full_name_en}</option>)}
              </NativeSelect>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ម៉ោង' : 'Hours'}</label>
                <Input type="number" step="any" value={tsHours} onChange={(e) => setTsHours(e.target.value)} required />
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{isKm ? 'អត្រា ($/ម៉ោង)' : 'Bill Rate ($/hr)'}</label>
                <Input type="number" step="any" value={tsRate} onChange={(e) => setTsRate(e.target.value)} required />
              </div>
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setTsModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={!projects?.length || !employees?.length || logTimesheet.isPending}>
                {isKm ? '+ កត់ត្រាម៉ោង' : '+ Log Timesheet'}
              </Button>
            </div>
          </form>
        </Modal>

        <div className="grid gap-4 md:grid-cols-3">
          <StatCard icon={Factory} label={t('mfgTitle')} value={workOrders?.length || 0} hint={`${boms?.length || 0} ${isKm ? 'រូបមន្ត BOM' : 'BOMs'}`} tone="default" />
          <StatCard icon={Briefcase} label={t('prjTitle')} value={projects?.length || 0} hint={`${timesheets?.length || 0} ${isKm ? 'តារាងម៉ោងការងារ' : 'Timesheets'}`} tone="info" />
          <StatCard icon={Landmark} label={t('famTitle')} value={assets?.length || 0} hint={t('famCount')} tone="gold" />
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card className="p-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold">{t('mfgTitle')}</h2>
              {!!boms?.length && !!warehouses?.length && (
                <Button size="sm" variant="outline" onClick={() => setWoModalOpen(true)}>
                  <Plus className="size-3.5" /> {isKm ? '+ បង្កើត WO' : '+ New WO'}
                </Button>
              )}
            </div>
            <DataTable
              columns={[
                { accessorKey: 'doc_no', header: isKm ? 'លេខ WO' : 'WO No' },
                { accessorKey: 'planned_qty', header: isKm ? 'ផែនការ' : 'Planned Qty' },
                { accessorKey: 'completed_qty', header: isKm ? 'សម្រេចបាន' : 'Completed Qty' },
                { accessorKey: 'status', header: isKm ? 'ស្ថានភាព' : 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
                {
                  id: 'act',
                  header: isKm ? 'សកម្មភាព' : 'Action',
                  cell: ({ row }) => (
                    <div className="flex gap-1.5">
                      {row.original.status === 'DRAFT' && (
                        <Button size="sm" variant="secondary" onClick={() => startWo.mutate(row.original.id)}>{isKm ? 'ចាប់ផ្តើម' : 'Start'}</Button>
                      )}
                      {row.original.status !== 'COMPLETED' && (
                        <Button size="sm" variant="outline" onClick={() => completeWo.mutate(row.original.id)}>{isKm ? 'បញ្ចប់' : 'Complete'}</Button>
                      )}
                    </div>
                  ),
                },
              ]}
              data={workOrders || []}
            />
          </Card>

          <Card className="p-4 space-y-3">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-semibold">{t('prjTitle')}</h2>
              <Button size="sm" variant="outline" onClick={() => setPrjModalOpen(true)}>
                <Plus className="size-3.5" /> {isKm ? '+ បន្ថែមគម្រោង' : '+ Add Project'}
              </Button>
            </div>
            <DataTable
              columns={[
                { accessorKey: 'project_code', header: isKm ? 'កូដ' : 'Code' },
                { accessorKey: 'name_en', header: isKm ? 'ឈ្មោះគម្រោង' : 'Project Name' },
                { accessorKey: 'budget_base', header: isKm ? 'ថវិកា ($)' : 'Budget ($)' },
                { accessorKey: 'status', header: isKm ? 'ស្ថានភាព' : 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
                {
                  id: 'bill',
                  header: isKm ? 'ចេញវិក្កយបត្រ' : 'Billing',
                  cell: ({ row }) => (
                    <Button size="sm" variant="outline" onClick={() => billProject.mutate(row.original.id)}>
                      {isKm ? 'គិតថ្លៃម៉ោង' : 'Bill Hours'}
                    </Button>
                  ),
                },
              ]}
              data={projects || []}
            />
          </Card>
        </div>

        <Card className="p-4 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold khmer-safe">{isKm ? 'តារាងម៉ោងការងារគម្រោង (M12 FR-126)' : 'Project Timesheets (M12 FR-126)'}</h2>
            <Button size="sm" variant="outline" onClick={() => setTsModalOpen(true)} disabled={!projects?.length || !employees?.length}>
              <Plus className="size-3.5" /> {isKm ? '+ កត់ត្រាម៉ោង' : '+ Log Timesheet'}
            </Button>
          </div>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3 text-xs">
            {(timesheets || []).slice(0, 9).map((ts) => (
              <div key={ts.id} className="flex items-center justify-between rounded border px-3 py-2">
                <div>
                  <p className="font-mono font-medium">{ts.work_date} · {ts.hours}h @ ${ts.hourly_bill_rate_base}/hr</p>
                </div>
                <Badge tone={ts.is_billed ? 'success' : 'warning'}>{ts.is_billed ? 'BILLED' : 'UNBILLED'}</Badge>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </ErpShell>
  );
}
