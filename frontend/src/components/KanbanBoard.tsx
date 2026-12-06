'use client';

import { GripVertical, ExternalLink } from 'lucide-react';
import { useState } from 'react';
import { Badge, NativeSelect } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';

export interface KanbanColumn {
  key: string;
  labelEn: string;
  labelKm: string;
  tone?: 'default' | 'info' | 'warning' | 'success' | 'danger' | 'primary';
}

export interface KanbanCardItem {
  id: string;
  title: string;
  subtitle?: string;
  stage: string;
  amountValue?: number;
  amountLabel?: string;
  metaLabel?: string;
  href?: string;
}

export function KanbanBoard({
  columns,
  items,
  isKm,
  onMoveStage,
  renderAction,
}: {
  columns: KanbanColumn[];
  items: KanbanCardItem[];
  isKm: boolean;
  onMoveStage: (itemId: string, newStage: string) => void;
  renderAction?: (item: KanbanCardItem) => React.ReactNode;
}) {
  const [draggingId, setDraggingId] = useState<string | null>(null);
  const [hoverStage, setHoverStage] = useState<string | null>(null);

  return (
    <div className="grid gap-3 md:grid-cols-3 xl:grid-cols-5 overflow-x-auto pb-1">
      {columns.map((col) => {
        const colItems = items.filter((it) => it.stage.toUpperCase() === col.key.toUpperCase());
        const colSum = colItems.reduce((acc, it) => acc + (it.amountValue || 0), 0);
        const isOver = hoverStage === col.key;

        return (
          <div
            key={col.key}
            data-kanban-col={col.key}
            onDragOver={(e) => {
              e.preventDefault();
              if (hoverStage !== col.key) setHoverStage(col.key);
            }}
            onDragLeave={() => {
              if (hoverStage === col.key) setHoverStage(null);
            }}
            onDrop={(e) => {
              e.preventDefault();
              const droppedId = e.dataTransfer.getData('text/plain') || draggingId;
              setHoverStage(null);
              setDraggingId(null);
              if (droppedId) {
                const existing = items.find((i) => i.id === droppedId);
                if (existing && existing.stage.toUpperCase() !== col.key.toUpperCase()) {
                  onMoveStage(droppedId, col.key);
                }
              }
            }}
            className={`flex min-h-[260px] flex-col rounded-xl border bg-muted/20 p-2.5 transition-colors ${
              isOver ? 'border-primary bg-primary/5 ring-2 ring-primary/20' : ''
            }`}
          >
            <div className="mb-2.5 flex items-center justify-between gap-2 px-1">
              <div className="flex items-center gap-1.5 min-w-0">
                <Badge tone={col.tone || 'default'}>{isKm ? col.labelKm : col.labelEn}</Badge>
                <span className="text-xs font-mono text-muted-foreground">({colItems.length})</span>
              </div>
              {colSum > 0 && (
                <span className="text-[11px] font-mono font-semibold text-foreground/80">
                  ${colSum.toLocaleString(undefined, { maximumFractionDigits: 0 })}
                </span>
              )}
            </div>

            <div className="space-y-2 flex-1">
              {colItems.length === 0 ? (
                <div className="flex h-24 items-center justify-center rounded-lg border border-dashed text-[11px] text-muted-foreground">
                  {isKm ? 'ទាញកាតមកដាក់ទីនេះ' : 'Drop cards here'}
                </div>
              ) : (
                colItems.map((item) => (
                  <div
                    key={item.id}
                    draggable
                    data-kanban-card={item.id}
                    onDragStart={(e) => {
                      setDraggingId(item.id);
                      e.dataTransfer.setData('text/plain', item.id);
                      e.dataTransfer.effectAllowed = 'move';
                    }}
                    onDragEnd={() => {
                      setDraggingId(null);
                      setHoverStage(null);
                    }}
                    className={`group cursor-grab active:cursor-grabbing rounded-lg border bg-card p-2.5 shadow-sm transition hover:border-primary/50 ${
                      draggingId === item.id ? 'opacity-50' : ''
                    }`}
                  >
                    <div className="flex items-start justify-between gap-1.5">
                      <div className="flex items-start gap-1.5 min-w-0">
                        <GripVertical className="mt-0.5 size-3.5 shrink-0 text-muted-foreground/60" />
                        <div className="min-w-0">
                          <p className="text-xs font-semibold leading-snug break-words">{item.title}</p>
                          {item.subtitle && <p className="mt-0.5 text-[11px] text-muted-foreground truncate">{item.subtitle}</p>}
                        </div>
                      </div>
                      {item.href && (
                        <Link href={item.href} className="shrink-0 text-muted-foreground hover:text-primary" title="Detail">
                          <ExternalLink className="size-3" />
                        </Link>
                      )}
                    </div>

                    <div className="mt-2 flex items-center justify-between gap-2 text-[11px]">
                      {item.amountLabel ? <span className="font-mono font-semibold text-primary">{item.amountLabel}</span> : <span />}
                      {item.metaLabel && <span className="font-mono text-muted-foreground">{item.metaLabel}</span>}
                    </div>

                    <div className="mt-2 flex items-center justify-between gap-1.5 border-t pt-1.5">
                      <NativeSelect
                        value={item.stage}
                        onChange={(e) => onMoveStage(item.id, e.target.value)}
                        className="h-6 text-[11px]"
                        aria-label={`Move ${item.title}`}
                      >
                        {columns.map((c) => (
                          <option key={c.key} value={c.key}>
                            {isKm ? c.labelKm : c.labelEn}
                          </option>
                        ))}
                      </NativeSelect>
                      {renderAction ? renderAction(item) : null}
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
