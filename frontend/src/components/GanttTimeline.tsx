'use client';

import { useState } from 'react';
import { Badge, Button, StatusBadge } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';

export interface GanttProjectRow {
  id: string;
  project_code: string;
  name_en: string;
  start_date: string;
  end_date?: string | null;
  status: string;
  budget_base?: string;
}

export interface GanttTaskRow {
  id: string;
  project_id: string;
  name: string;
  status: string;
  due_date?: string | null;
  planned_hours?: string;
}

const MONTHS_2026 = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

function toDayOffset(dateStr: string, winStartMs: number, winSpanMs: number): number {
  const t = new Date(dateStr).getTime();
  if (Number.isNaN(t)) return 0;
  return Math.max(0, Math.min(100, ((t - winStartMs) / winSpanMs) * 100));
}

export function GanttTimeline({
  projects,
  tasks,
  isKm,
}: {
  projects: GanttProjectRow[];
  tasks: GanttTaskRow[];
  isKm: boolean;
}) {
  const [quarter, setQuarter] = useState<'ALL' | 'Q1' | 'Q2' | 'Q3' | 'Q4'>('ALL');
  const year = projects[0]?.start_date?.slice(0, 4) || String(new Date().getFullYear());

  const qBounds: Record<typeof quarter, [string, string, string[]]> = {
    ALL: [`${year}-01-01`, `${year}-12-31`, MONTHS_2026],
    Q1: [`${year}-01-01`, `${year}-03-31`, MONTHS_2026.slice(0, 3)],
    Q2: [`${year}-04-01`, `${year}-06-30`, MONTHS_2026.slice(3, 6)],
    Q3: [`${year}-07-01`, `${year}-09-30`, MONTHS_2026.slice(6, 9)],
    Q4: [`${year}-10-01`, `${year}-12-31`, MONTHS_2026.slice(9, 12)],
  };

  const [winStartStr, winEndStr, visibleMonths] = qBounds[quarter];
  const winStartMs = new Date(winStartStr).getTime();
  const winSpanMs = Math.max(1, new Date(winEndStr).getTime() - winStartMs);
  const todayPct = toDayOffset(new Date().toISOString().slice(0, 10), winStartMs, winSpanMs);

  return (
    <div className="space-y-3" data-testid="gantt-timeline">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs text-muted-foreground">
          {isKm
            ? 'តារាងពេលវេលា Gantt សម្រាប់គម្រោង និងភារកិច្ច'
            : `Interactive Project & Task Gantt Schedule (${year})`}
        </p>
        <div className="flex flex-wrap gap-1.5">
          {(['ALL', 'Q1', 'Q2', 'Q3', 'Q4'] as const).map((q) => (
            <Button key={q} size="xs" variant={quarter === q ? 'default' : 'outline'} onClick={() => setQuarter(q)}>
              {q === 'ALL' ? (isKm ? 'ពេញមួយឆ្នាំ' : 'Full Year') : q}
            </Button>
          ))}
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border bg-card">
        <div className="min-w-[780px]">
          <div className="grid grid-cols-12 border-b bg-muted/40 text-[11px] font-semibold text-muted-foreground">
            <div className="col-span-4 px-3 py-2">{isKm ? 'គម្រោង / ភារកិច្ច' : 'Project / Task'}</div>
            <div className="col-span-8 grid" style={{ gridTemplateColumns: `repeat(${visibleMonths.length}, minmax(0, 1fr))` }}>
              {visibleMonths.map((m) => (
                <div key={m} className="border-l px-1.5 py-2 text-center font-mono">
                  {m}
                </div>
              ))}
            </div>
          </div>

          {projects.length === 0 ? (
            <div className="p-6 text-center text-xs text-muted-foreground">
              {isKm ? 'មិនទាន់មានគម្រោងសម្រាប់បង្ហាញលើ Gantt ទេ។' : 'No projects available for Gantt timeline.'}
            </div>
          ) : (
            <div className="divide-y relative">
              {projects.map((p) => {
                const pStart = p.start_date || `${year}-01-01`;
                const pEnd = p.end_date || `${year}-12-31`;
                const startPct = toDayOffset(pStart, winStartMs, winSpanMs);
                const endPct = toDayOffset(pEnd, winStartMs, winSpanMs);
                const widthPct = Math.max(4, endPct - startPct);
                const projTasks = tasks.filter((t) => t.project_id === p.id);

                return (
                  <div key={p.id}>
                    <div className="grid grid-cols-12 items-center bg-muted/10 hover:bg-muted/30">
                      <div className="col-span-4 flex items-center justify-between gap-2 px-3 py-2">
                        <Link href={`/projects/${p.id}`} className="truncate text-xs font-semibold hover:text-primary">
                          <span className="font-mono text-primary mr-1.5">{p.project_code}</span>
                          {p.name_en}
                        </Link>
                        <StatusBadge status={p.status} />
                      </div>
                      <div className="col-span-8 relative h-9 border-l px-1 flex items-center">
                        <div
                          className="absolute top-0 bottom-0 w-px bg-rose-500/50 z-10 pointer-events-none"
                          style={{ left: `${todayPct}%` }}
                          title="Today"
                        />
                        <div
                          className="relative h-5 rounded-full bg-primary/85 text-[10px] font-mono text-primary-foreground flex items-center px-2 shadow-sm overflow-hidden whitespace-nowrap"
                          style={{ marginLeft: `${startPct}%`, width: `${Math.min(100 - startPct, widthPct)}%` }}
                          title={`${pStart} → ${p.end_date || 'Open'}`}
                        >
                          {pStart.slice(5)} → {pEnd.slice(5)}
                        </div>
                      </div>
                    </div>

                    {projTasks.map((t) => {
                      const due = t.due_date || pEnd || pStart;
                      const duePct = toDayOffset(due, winStartMs, winSpanMs);
                      const taskLeft = Math.max(startPct, duePct - 10);
                      const taskWidth = Math.max(5, duePct - taskLeft);
                      const barTone =
                        t.status === 'done'
                          ? 'bg-emerald-500/80 text-white'
                          : t.status === 'in_progress'
                            ? 'bg-amber-500/85 text-white'
                            : 'bg-sky-500/75 text-white';

                      return (
                        <div key={t.id} className="grid grid-cols-12 items-center text-xs hover:bg-accent/20">
                          <div className="col-span-4 flex items-center justify-between gap-2 pl-7 pr-3 py-1.5">
                            <span className="truncate text-[11px]">↳ {t.name}</span>
                            <Badge tone={t.status === 'done' ? 'success' : t.status === 'in_progress' ? 'warning' : 'info'}>
                              {t.status}
                            </Badge>
                          </div>
                          <div className="col-span-8 relative h-7 border-l flex items-center">
                            <div
                              className={`h-3.5 rounded ${barTone} text-[9px] font-mono flex items-center px-1.5 whitespace-nowrap overflow-hidden`}
                              style={{ marginLeft: `${taskLeft}%`, width: `${Math.min(100 - taskLeft, taskWidth)}%` }}
                              title={`${t.name} (Due ${due} · ${t.planned_hours || 0}h)`}
                            >
                              {t.planned_hours ? `${Number(t.planned_hours).toFixed(0)}h` : ''}
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
