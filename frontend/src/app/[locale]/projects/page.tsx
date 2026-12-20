'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { CalendarRange, FolderKanban, Kanban, List, Plus } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { GanttProjectRow, GanttTaskRow, GanttTimeline } from '@/components/GanttTimeline';
import { KanbanBoard, KanbanColumn } from '@/components/KanbanBoard';
import { Alert, Button, Card, Input, Modal, NativeSelect, PageHeader, StatCard, StatusBadge } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch } from '@/lib/api';

const TASK_COLS: KanbanColumn[] = [
  { key: 'todo', labelEn: 'To Do', labelKm: 'ត្រូវធ្វើ', tone: 'default' },
  { key: 'in_progress', labelEn: 'In Progress', labelKm: 'កំពុងអនុវត្ត', tone: 'info' },
  { key: 'review', labelEn: 'Review', labelKm: 'ត្រួតពិនិត្យ', tone: 'warning' },
  { key: 'done', labelEn: 'Done', labelKm: 'រួចរាល់', tone: 'success' },
];

export default function ProjectsPage() {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [view, setView] = useState<'kanban' | 'gantt' | 'list'>('gantt');

  const [projCode, setProjCode] = useState('');
  const [projName, setProjName] = useState('');
  const [projBudget, setProjBudget] = useState('12000');

  const [taskName, setTaskName] = useState('');
  const [taskProjId, setTaskProjId] = useState('');
  const [taskHours, setTaskHours] = useState('16');
  const [taskDue, setTaskDue] = useState('2026-12-20');
  const [projModalOpen, setProjModalOpen] = useState(false);
  const [taskModalOpen, setTaskModalOpen] = useState(false);

  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: projectsRaw } = useQuery({
    queryKey: ['prj-projects'],
    queryFn: () => apiFetch<GanttProjectRow[] | { items: GanttProjectRow[] }>('/projects'),
  });
  const { data: tasksRaw } = useQuery({
    queryKey: ['prj-tasks'],
    queryFn: () => apiFetch<GanttTaskRow[] | { items: GanttTaskRow[] }>('/projects/tasks'),
  });
  const projects = Array.isArray(projectsRaw) ? projectsRaw : projectsRaw?.items || [];
  const tasks = Array.isArray(tasksRaw) ? tasksRaw : tasksRaw?.items || [];

  const createProject = useMutation({
    mutationFn: () =>
      apiFetch('/projects', {
        method: 'POST',
        body: JSON.stringify({
          project_code: projCode,
          name_en: projName,
          budget_base: projBudget,
          start_date: '2026-01-15',
          end_date: '2026-12-15',
        }),
      }),
    onSuccess: () => {
      setErr('');
      setProjCode('');
      setProjName('');
      setMsg(isKm ? 'បានបង្កើតគម្រោងថ្មី។' : 'Project created.');
      qc.invalidateQueries({ queryKey: ['prj-projects'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const createTask = useMutation({
    mutationFn: () =>
      apiFetch('/projects/tasks', {
        method: 'POST',
        body: JSON.stringify({
          project_id: taskProjId || projects?.[0]?.id,
          name: taskName,
          planned_hours: Number(taskHours || 8),
          due_date: taskDue,
          status: 'todo',
        }),
      }),
    onSuccess: () => {
      setErr('');
      setTaskName('');
      setMsg(isKm ? 'បានបន្ថែមភារកិច្ចថ្មី។' : 'Task added to board & Gantt.');
      qc.invalidateQueries({ queryKey: ['prj-tasks'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const moveTask = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiFetch(`/projects/tasks/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['prj-tasks'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const projCols: ColumnDef<GanttProjectRow>[] = [
    { accessorKey: 'project_code', header: isKm ? 'កូដ' : 'Code', cell: ({ row }) => <span className="font-mono font-semibold">{row.original.project_code}</span> },
    { accessorKey: 'name_en', header: isKm ? 'ឈ្មោះគម្រោង' : 'Project Name' },
    { accessorKey: 'start_date', header: isKm ? 'ថ្ងៃចាប់ផ្តើម' : 'Start' },
    { accessorKey: 'end_date', header: isKm ? 'ថ្ងៃបញ្ចប់' : 'End' },
    { accessorKey: 'budget_base', header: isKm ? 'ថវិកា ($)' : 'Budget ($)', cell: ({ row }) => <span className="font-mono">${Number(row.original.budget_base || 0).toLocaleString()}</span> },
    { accessorKey: 'status', header: isKm ? 'ស្ថានភាព' : 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
    {
      id: 'detail',
      header: isKm ? 'លម្អិត' : 'Detail',
      cell: ({ row }) => (
        <Link href={`/projects/${row.original.id}`} className="text-xs font-medium text-primary hover:underline">
          {isKm ? 'បើក / Chatter' : 'Open / Chatter'}
        </Link>
      ),
    },
  ];

  const projNameMap = new Map(projects.map((p) => [p.id, `${p.project_code} — ${p.name_en}`]));

  return (
    <ErpShell>
      <div className="space-y-5">
        <PageHeader
          icon={FolderKanban}
          title={isKm ? 'ការគ្រប់គ្រងគម្រោង Gantt & Kanban' : 'Projects, Task Kanban & Gantt Schedule'}
          description={isKm ? 'កាលវិភាគ Gantt ភារកិច្ច Kanban និងថវិកាគម្រោង' : 'Interactive Gantt chart, drag-and-drop task Kanban, and project tracking'}
          actions={
            <div className="flex flex-wrap gap-1.5">
              <Button size="sm" variant={view === 'gantt' ? 'default' : 'outline'} onClick={() => setView('gantt')}>
                <CalendarRange className="size-3.5" /> {isKm ? 'តារាង Gantt' : 'Gantt'}
              </Button>
              <Button size="sm" variant={view === 'kanban' ? 'default' : 'outline'} onClick={() => setView('kanban')}>
                <Kanban className="size-3.5" /> {isKm ? 'ក្តារ Kanban' : 'Task Kanban'}
              </Button>
              <Button size="sm" variant={view === 'list' ? 'default' : 'outline'} onClick={() => setView('list')}>
                <List className="size-3.5" /> {isKm ? 'បញ្ជីគម្រោង' : 'Projects List'}
              </Button>
              <Button size="sm" variant="outline" onClick={() => setTaskModalOpen(true)} disabled={!projects.length}>
                <Plus className="size-3.5" /> {isKm ? 'បន្ថែមភារកិច្ច' : 'Add Task'}
              </Button>
              <Button size="sm" onClick={() => setProjModalOpen(true)}>
                <Plus className="size-3.5" /> {isKm ? 'គម្រោងថ្មី' : 'New Project'}
              </Button>
            </div>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Modal open={projModalOpen} onClose={() => setProjModalOpen(false)} title={isKm ? 'បន្ថែមគម្រោងថ្មី' : 'Create New Project'} size="md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createProject.mutate(undefined, { onSuccess: () => setProjModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{isKm ? 'កូដគម្រោង' : 'Project Code'} *</label>
                <Input value={projCode} onChange={(e) => setProjCode(e.target.value)} placeholder="PRJ-09" required />
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ថវិកា ($)' : 'Budget ($)'}</label>
                <Input type="number" step="any" value={projBudget} onChange={(e) => setProjBudget(e.target.value)} />
              </div>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ឈ្មោះគម្រោង' : 'Project Name'} *</label>
              <Input value={projName} onChange={(e) => setProjName(e.target.value)} placeholder={isKm ? 'ឈ្មោះគម្រោង' : 'Project Name'} required />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setProjModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={!projCode || !projName || createProject.isPending}>
                {isKm ? '+ បង្កើតគម្រោង' : '+ Create Project'}
              </Button>
            </div>
          </form>
        </Modal>

        <Modal open={taskModalOpen} onClose={() => setTaskModalOpen(false)} title={isKm ? 'បន្ថែមភារកិច្ចគម្រោង' : 'Add Project Task'} size="md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createTask.mutate(undefined, { onSuccess: () => setTaskModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'គម្រោង' : 'Project'}</label>
              <NativeSelect value={taskProjId || projects?.[0]?.id || ''} onChange={(e) => setTaskProjId(e.target.value)}>
                {(projects || []).map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.project_code} — {p.name_en}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ឈ្មោះភារកិច្ច' : 'Task Title'} *</label>
              <Input value={taskName} onChange={(e) => setTaskName(e.target.value)} placeholder={isKm ? 'ឈ្មោះភារកិច្ច' : 'Task Title'} required />
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ថ្ងៃផុតកំណត់' : 'Due Date'}</label>
                <Input type="date" value={taskDue} onChange={(e) => setTaskDue(e.target.value)} />
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ម៉ោងប៉ាន់ស្មាន' : 'Planned Hours'}</label>
                <Input type="number" step="any" value={taskHours} onChange={(e) => setTaskHours(e.target.value)} />
              </div>
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setTaskModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={!taskName || !(taskProjId || projects?.[0]?.id) || createTask.isPending}>
                {isKm ? '+ បន្ថែមភារកិច្ច' : '+ Add Task'}
              </Button>
            </div>
          </form>
        </Modal>

        <div className="grid gap-4 sm:grid-cols-4">
          <StatCard label={isKm ? 'គម្រោងសរុប' : 'Total Projects'} value={projects.length} />
          <StatCard label={isKm ? 'ភារកិច្ចសរុប' : 'Total Tasks'} value={tasks.length} tone="info" />
          <StatCard label={isKm ? 'កំពុងអនុវត្ត' : 'Tasks In Progress'} value={tasks.filter((t) => t.status === 'in_progress').length} tone="gold" />
          <StatCard label={isKm ? 'ភារកិច្ចរួចរាល់' : 'Tasks Done'} value={tasks.filter((t) => t.status === 'done').length} tone="success" />
        </div>

        {view === 'gantt' && (
          <Card className="p-4">
            <GanttTimeline projects={projects} tasks={tasks} isKm={isKm} />
          </Card>
        )}

        {view === 'kanban' && (
          <KanbanBoard
            columns={TASK_COLS}
            isKm={isKm}
            items={tasks.map((t) => ({
              id: t.id,
              title: t.name,
              subtitle: projNameMap.get(t.project_id) || 'Project Task',
              stage: t.status || 'todo',
              metaLabel: t.due_date || `${t.planned_hours || 0}h`,
              href: `/projects/${t.project_id}`,
            }))}
            onMoveStage={(id, status) => moveTask.mutate({ id, status })}
          />
        )}

        {view === 'list' && <DataTable columns={projCols} data={projects} />}
      </div>
    </ErpShell>
  );
}
