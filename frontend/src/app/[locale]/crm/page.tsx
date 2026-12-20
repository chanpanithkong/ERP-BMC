'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Kanban, List, Plus, UserPlus, Users } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { KanbanBoard, KanbanColumn } from '@/components/KanbanBoard';
import { Alert, Button, Card, Input, Modal, NativeSelect, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface CustomerRow {
  id: string;
  customer_code: string;
  name_en: string;
  name_km: string;
  phone: string | null;
  vat_tin: string | null;
  credit_limit_base: string;
  credit_status: string;
}

interface OpportunityRow {
  id: string;
  title: string;
  stage: string;
  expected_revenue_base: string;
  probability_pct: string;
}

export default function CrmPage() {
  const t = useTranslations('pages.crm');
  const tCommon = useTranslations('common');
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [nameEn, setNameEn] = useState('');
  const [phone, setPhone] = useState('');
  const [limit, setLimit] = useState('5000.0000');

  const [oppTitle, setOppTitle] = useState('');
  const [oppCustId, setOppCustId] = useState('');
  const [oppRev, setOppRev] = useState('1500.0000');
  const [oppView, setOppView] = useState<'kanban' | 'table'>('kanban');
  const [custModalOpen, setCustModalOpen] = useState(false);
  const [oppModalOpen, setOppModalOpen] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const OPP_COLUMNS: KanbanColumn[] = [
    { key: 'QUALIFIED', labelEn: 'Qualified', labelKm: 'មានសក្តានុពល', tone: 'info' },
    { key: 'PROPOSAL', labelEn: 'Proposal', labelKm: 'ដាក់សំណើ', tone: 'primary' },
    { key: 'NEGOTIATION', labelEn: 'Negotiation', labelKm: 'កំពុងចរចា', tone: 'warning' },
    { key: 'WON', labelEn: 'Won', labelKm: 'ឈ្នះ', tone: 'success' },
    { key: 'LOST', labelEn: 'Lost', labelKm: 'បាត់បង់', tone: 'danger' },
  ];

  const moveOppStage = useMutation({
    mutationFn: ({ id, stage }: { id: string; stage: string }) =>
      apiFetch(`/crm/opportunities/${id}`, { method: 'PATCH', body: JSON.stringify({ stage }) }),
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['crm-opps'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const { data } = useQuery({
    queryKey: ['crm-customers'],
    queryFn: () => apiFetch<{ items: CustomerRow[] }>('/crm/customers?limit=200'),
  });
  const { data: opps } = useQuery({
    queryKey: ['crm-opps'],
    queryFn: () => apiFetch<OpportunityRow[]>('/crm/opportunities'),
  });

  const createCust = useMutation({
    mutationFn: () =>
      apiFetch('/crm/customers', {
        method: 'POST',
        body: JSON.stringify({ name_en: nameEn, phone, credit_limit_base: limit }),
      }),
    onSuccess: () => {
      setErr('');
      setNameEn('');
      setPhone('');
      qc.invalidateQueries({ queryKey: ['crm-customers'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const createOpp = useMutation({
    mutationFn: () =>
      apiFetch('/crm/opportunities', {
        method: 'POST',
        body: JSON.stringify({
          title: oppTitle,
          customer_id: oppCustId || data?.items?.[0]?.id,
          expected_revenue_base: oppRev,
        }),
      }),
    onSuccess: () => {
      setErr('');
      setOppTitle('');
      setMsg('Opportunity created.');
      qc.invalidateQueries({ queryKey: ['crm-opps'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const convertOpp = useMutation({
    mutationFn: (id: string) => apiFetch<{ doc_no: string }>(`/crm/opportunities/${id}/convert`, { method: 'POST' }),
    onSuccess: (d) => {
      setErr('');
      setMsg(`Converted opportunity to Quotation ${d.doc_no}`);
      qc.invalidateQueries({ queryKey: ['crm-opps'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const columns: ColumnDef<CustomerRow>[] = [
    { accessorKey: 'customer_code', header: isKm ? 'កូដអតិថិជន' : 'Code', cell: ({ row }) => <span className="font-mono font-semibold">{row.original.customer_code}</span> },
    { accessorKey: 'name_en', header: t('namePlaceholder') },
    { accessorKey: 'name_km', header: isKm ? 'ឈ្មោះជាភាសាខ្មែរ' : 'Name (KM)' },
    { accessorKey: 'phone', header: t('phonePlaceholder') },
    { accessorKey: 'vat_tin', header: isKm ? 'លេខអត្តសញ្ញាណកម្ម VAT' : 'VAT TIN' },
    { accessorKey: 'credit_limit_base', header: t('creditLimitPlaceholder'), cell: ({ row }) => <span className="tabular">${Number(row.original.credit_limit_base).toLocaleString()}</span> },
    { accessorKey: 'credit_status', header: tCommon('status'), cell: ({ row }) => <StatusBadge status={row.original.credit_status} /> },
  ];

  const oppCols: ColumnDef<OpportunityRow>[] = [
    { accessorKey: 'title', header: isKm ? 'ចំណងជើងឱកាសលក់' : 'Opportunity Title' },
    { accessorKey: 'expected_revenue_base', header: isKm ? 'ចំណូលរំពឹងទុក ($)' : 'Expected Revenue ($)' },
    { accessorKey: 'probability_pct', header: isKm ? 'ភាគរយជោគជ័យ (%)' : 'Win Prob (%)' },
    { accessorKey: 'stage', header: isKm ? 'ដំណាក់កាល' : 'Stage', cell: ({ row }) => <StatusBadge status={row.original.stage} /> },
    {
      id: 'actions',
      header: tCommon('actions'),
      cell: ({ row }) =>
        row.original.stage !== 'WON' ? (
          <Button size="sm" variant="outline" onClick={() => convertOpp.mutate(row.original.id)}>
            {isKm ? 'បម្លែង → សម្រង់តម្លៃ' : 'Convert → Quote'}
          </Button>
        ) : null,
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={Users}
          title={t('title')}
          description={t('desc')}
          actions={
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" onClick={() => setOppModalOpen(true)}>
                <Plus className="size-4" />
                {isKm ? 'បន្ថែមឱកាសលក់' : 'Add Opportunity'}
              </Button>
              <Button onClick={() => setCustModalOpen(true)}>
                <UserPlus className="size-4" />
                {t('createCustomer')}
              </Button>
            </div>
          }
        />
        {err && <Alert tone="danger">{err}</Alert>}
        {msg && <Alert tone="success">{msg}</Alert>}

        <Modal open={custModalOpen} onClose={() => setCustModalOpen(false)} title={t('createCustomer')} size="md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createCust.mutate(undefined, { onSuccess: () => setCustModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{t('namePlaceholder')} *</label>
              <Input value={nameEn} onChange={(e) => setNameEn(e.target.value)} placeholder={t('namePlaceholder')} required />
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{t('phonePlaceholder')}</label>
                <Input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder={t('phonePlaceholder')} />
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{t('creditLimitPlaceholder')}</label>
                <Input value={limit} onChange={(e) => setLimit(e.target.value)} placeholder={t('creditLimitPlaceholder')} />
              </div>
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setCustModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={createCust.isPending}>
                {createCust.isPending ? 'Saving...' : t('createCustomer')}
              </Button>
            </div>
          </form>
        </Modal>

        <Modal
          open={oppModalOpen}
          onClose={() => setOppModalOpen(false)}
          title={isKm ? 'បន្ថែមឱកាសលក់ថ្មី (M05)' : 'Add Sales Pipeline Opportunity'}
          size="md"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createOpp.mutate(undefined, { onSuccess: () => setOppModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">
                {isKm ? 'ចំណងជើងឱកាសលក់' : 'Opportunity Title'} *
              </label>
              <Input value={oppTitle} onChange={(e) => setOppTitle(e.target.value)} placeholder={isKm ? 'ចំណងជើងឱកាសលក់' : 'Opportunity Title'} required />
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{isKm ? 'អតិថិជន' : 'Customer'}</label>
                <NativeSelect value={oppCustId || data?.items?.[0]?.id || ''} onChange={(e) => setOppCustId(e.target.value)}>
                  {data?.items?.map((c) => <option key={c.id} value={c.id}>{isKm && c.name_km ? c.name_km : c.name_en}</option>)}
                </NativeSelect>
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">
                  {isKm ? 'តម្លៃរំពឹងទុក ($)' : 'Expected Value ($)'}
                </label>
                <Input value={oppRev} onChange={(e) => setOppRev(e.target.value)} placeholder={isKm ? 'តម្លៃរំពឹងទុក ($)' : 'Expected Value ($)'} />
              </div>
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setOppModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={!oppTitle || createOpp.isPending}>
                {isKm ? '+ បន្ថែមឱកាសលក់' : '+ Add Opportunity'}
              </Button>
            </div>
          </form>
        </Modal>

        <DataTable columns={columns} data={data?.items || []} />

        <Card className="p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold khmer-safe">
              {isKm ? 'ឱកាសលក់ក្នុងបំពង់បង្ហូរ CRM (M05)' : 'M05 Sales Pipeline Opportunities'}
            </h2>
            <div className="flex gap-1.5">
              <Button size="xs" variant={oppView === 'kanban' ? 'default' : 'outline'} onClick={() => setOppView('kanban')}>
                <Kanban className="size-3.5" /> {isKm ? 'ផ្ទាំង Kanban' : 'Kanban'}
              </Button>
              <Button size="xs" variant={oppView === 'table' ? 'default' : 'outline'} onClick={() => setOppView('table')}>
                <List className="size-3.5" /> {isKm ? 'តារាង' : 'Table'}
              </Button>
              <Button size="xs" onClick={() => setOppModalOpen(true)}>
                <Plus className="size-3.5" /> {isKm ? 'ឱកាសថ្មី' : 'New Deal'}
              </Button>
            </div>
          </div>
          {oppView === 'kanban' ? (
            <KanbanBoard
              columns={OPP_COLUMNS}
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
              onMoveStage={(id, stage) => moveOppStage.mutate({ id, stage })}
              renderAction={(it) =>
                it.stage !== 'WON' ? (
                  <Button size="xs" variant="outline" onClick={() => convertOpp.mutate(it.id)}>
                    {isKm ? 'សម្រង់' : 'Quote'}
                  </Button>
                ) : null
              }
            />
          ) : (
            <DataTable columns={oppCols} data={opps || []} />
          )}
        </Card>
      </div>
    </ErpShell>
  );
}
