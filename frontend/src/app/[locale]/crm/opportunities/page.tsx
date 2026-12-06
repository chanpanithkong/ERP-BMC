'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Kanban, List, TrendingUp } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { KanbanBoard, KanbanColumn } from '@/components/KanbanBoard';
import { Alert, Button, Card, Input, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch } from '@/lib/api';

interface OpportunityRow {
  id: string;
  title: string;
  stage: string;
  expected_revenue_base: string;
  probability_pct: string;
}

const STAGE_COLS: KanbanColumn[] = [
  { key: 'QUALIFIED', labelEn: 'Qualified', labelKm: 'មានសក្តានុពល', tone: 'info' },
  { key: 'PROPOSAL', labelEn: 'Proposal', labelKm: 'ដាក់សំណើ', tone: 'primary' },
  { key: 'NEGOTIATION', labelEn: 'Negotiation', labelKm: 'កំពុងចរចា', tone: 'warning' },
  { key: 'WON', labelEn: 'Won', labelKm: 'ឈ្នះ', tone: 'success' },
  { key: 'LOST', labelEn: 'Lost', labelKm: 'បាត់បង់', tone: 'danger' },
];

export default function CrmOpportunitiesPage() {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [view, setView] = useState<'kanban' | 'table'>('kanban');
  const [title, setTitle] = useState('');
  const [rev, setRev] = useState('2500.0000');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: opps } = useQuery({
    queryKey: ['crm-opps'],
    queryFn: () => apiFetch<OpportunityRow[]>('/crm/opportunities'),
  });

  const createOpp = useMutation({
    mutationFn: () =>
      apiFetch('/crm/opportunities', {
        method: 'POST',
        body: JSON.stringify({ title, expected_revenue_base: rev, stage: 'QUALIFIED' }),
      }),
    onSuccess: () => {
      setErr('');
      setTitle('');
      setMsg(isKm ? 'បានបង្កើតឱកាសលក់ថ្មី។' : 'Opportunity added to pipeline.');
      qc.invalidateQueries({ queryKey: ['crm-opps'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const moveStage = useMutation({
    mutationFn: ({ id, stage }: { id: string; stage: string }) =>
      apiFetch(`/crm/opportunities/${id}`, { method: 'PATCH', body: JSON.stringify({ stage }) }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['crm-opps'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const cols: ColumnDef<OpportunityRow>[] = [
    { accessorKey: 'title', header: isKm ? 'ឱកាសលក់' : 'Opportunity' },
    { accessorKey: 'stage', header: isKm ? 'ដំណាក់កាល' : 'Stage', cell: ({ row }) => <StatusBadge status={row.original.stage} /> },
    { accessorKey: 'expected_revenue_base', header: isKm ? 'តម្លៃ ($)' : 'Value ($)' },
    { accessorKey: 'probability_pct', header: isKm ? 'ភាគរយ (%)' : 'Prob (%)' },
    {
      id: 'detail',
      header: isKm ? 'លម្អិត' : 'Detail',
      cell: ({ row }) => (
        <Link href={`/crm/opportunities/${row.original.id}`} className="text-xs font-medium text-primary hover:underline">
          {isKm ? 'បើក' : 'Open'}
        </Link>
      ),
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-5">
        <PageHeader
          icon={TrendingUp}
          title={isKm ? 'បំពង់បង្ហូរការលក់ Kanban (CRM)' : 'Sales Pipeline & Opportunities Kanban'}
          description={isKm ? 'អូស និងទម្លាក់កាតឱកាសលក់រវាងដំណាក់កាល' : 'Drag-and-drop CRM opportunities across pipeline stages'}
          actions={
            <div className="flex gap-1.5">
              <Button size="sm" variant={view === 'kanban' ? 'default' : 'outline'} onClick={() => setView('kanban')}>
                <Kanban className="size-3.5" /> Kanban
              </Button>
              <Button size="sm" variant={view === 'table' ? 'default' : 'outline'} onClick={() => setView('table')}>
                <List className="size-3.5" /> {isKm ? 'តារាង' : 'Table'}
              </Button>
            </div>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Card className="p-3.5">
          <div className="grid gap-2 sm:grid-cols-3">
            <Input value={title} onChange={(e) => setTitle(e.target.value)} placeholder={isKm ? 'ឈ្មោះឱកាសលក់ថ្មី' : 'New opportunity title'} />
            <Input value={rev} onChange={(e) => setRev(e.target.value)} placeholder={isKm ? 'ចំណូលរំពឹងទុក ($)' : 'Expected value ($)'} />
            <Button onClick={() => createOpp.mutate()} disabled={!title || createOpp.isPending}>
              {isKm ? '+ បន្ថែមឱកាស' : '+ Add Opportunity'}
            </Button>
          </div>
        </Card>

        {view === 'kanban' ? (
          <KanbanBoard
            columns={STAGE_COLS}
            isKm={isKm}
            items={(opps || []).map((o) => ({
              id: o.id,
              title: o.title,
              stage: o.stage || 'QUALIFIED',
              amountValue: Number(o.expected_revenue_base || 0),
              amountLabel: `$${Number(o.expected_revenue_base || 0).toLocaleString()}`,
              metaLabel: `${Number(o.probability_pct || 0).toFixed(0)}%`,
              href: `/crm/opportunities/${o.id}`,
            }))}
            onMoveStage={(id, stage) => moveStage.mutate({ id, stage })}
          />
        ) : (
          <DataTable columns={cols} data={opps || []} />
        )}
      </div>
    </ErpShell>
  );
}
