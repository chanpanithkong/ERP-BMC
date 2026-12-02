'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Users } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Button, Card, Input, NativeSelect, PageHeader, StatusBadge } from '@/components/ui/primitives';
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
  const qc = useQueryClient();
  const [nameEn, setNameEn] = useState('');
  const [phone, setPhone] = useState('');
  const [limit, setLimit] = useState('5000.0000');

  const [oppTitle, setOppTitle] = useState('');
  const [oppCustId, setOppCustId] = useState('');
  const [oppRev, setOppRev] = useState('1500.0000');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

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
    { accessorKey: 'customer_code', header: 'Code', cell: ({ row }) => <span className="font-mono font-semibold">{row.original.customer_code}</span> },
    { accessorKey: 'name_en', header: t('namePlaceholder') },
    { accessorKey: 'name_km', header: 'Name (KM)' },
    { accessorKey: 'phone', header: t('phonePlaceholder') },
    { accessorKey: 'vat_tin', header: 'VAT TIN' },
    { accessorKey: 'credit_limit_base', header: t('creditLimitPlaceholder'), cell: ({ row }) => <span className="tabular">${Number(row.original.credit_limit_base).toLocaleString()}</span> },
    { accessorKey: 'credit_status', header: tCommon('status'), cell: ({ row }) => <StatusBadge status={row.original.credit_status} /> },
  ];

  const oppCols: ColumnDef<OpportunityRow>[] = [
    { accessorKey: 'title', header: 'Opportunity Title' },
    { accessorKey: 'expected_revenue_base', header: 'Expected Revenue ($)' },
    { accessorKey: 'probability_pct', header: 'Win Prob (%)' },
    { accessorKey: 'stage', header: 'Stage', cell: ({ row }) => <StatusBadge status={row.original.stage} /> },
    {
      id: 'actions',
      header: 'Actions',
      cell: ({ row }) =>
        row.original.stage !== 'WON' ? (
          <Button size="sm" variant="outline" onClick={() => convertOpp.mutate(row.original.id)}>Convert → Quote</Button>
        ) : null,
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader icon={Users} title={t('title')} description={t('desc')} />
        {err && <Alert tone="danger">{err}</Alert>}
        {msg && <Alert tone="success">{msg}</Alert>}

        <Card className="p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createCust.mutate();
            }}
            className="grid gap-3 sm:grid-cols-4"
          >
            <Input value={nameEn} onChange={(e) => setNameEn(e.target.value)} placeholder={t('namePlaceholder')} required />
            <Input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder={t('phonePlaceholder')} />
            <Input value={limit} onChange={(e) => setLimit(e.target.value)} placeholder={t('creditLimitPlaceholder')} />
            <Button type="submit">{t('createCustomer')}</Button>
          </form>
        </Card>

        <DataTable columns={columns} data={data?.items || []} />

        <Card className="p-4 space-y-3">
          <h2 className="text-sm font-semibold">M05 Sales Pipeline Opportunities</h2>
          <div className="grid gap-2 sm:grid-cols-4">
            <Input value={oppTitle} onChange={(e) => setOppTitle(e.target.value)} placeholder="Opportunity Title" />
            <NativeSelect value={oppCustId || data?.items?.[0]?.id || ''} onChange={(e) => setOppCustId(e.target.value)}>
              {data?.items?.map((c) => <option key={c.id} value={c.id}>{c.name_en}</option>)}
            </NativeSelect>
            <Input value={oppRev} onChange={(e) => setOppRev(e.target.value)} placeholder="Expected Value ($)" />
            <Button onClick={() => createOpp.mutate()} disabled={!oppTitle || createOpp.isPending}>+ Add Opportunity</Button>
          </div>
          <DataTable columns={oppCols} data={opps || []} />
        </Card>
      </div>
    </ErpShell>
  );
}
