'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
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

const columns: ColumnDef<CustomerRow>[] = [
  { accessorKey: 'customer_code', header: 'Code' },
  { accessorKey: 'name_en', header: 'Customer (EN)' },
  { accessorKey: 'name_km', header: 'Customer (KM)' },
  { accessorKey: 'phone', header: 'Phone (+855)' },
  { accessorKey: 'vat_tin', header: 'VAT TIN' },
  { accessorKey: 'credit_limit_base', header: 'Credit Limit ($)', cell: ({ row }) => `$${Number(row.original.credit_limit_base).toLocaleString()}` },
  { accessorKey: 'credit_status', header: 'Status' },
];

export default function CrmPage() {
  const qc = useQueryClient();
  const [nameEn, setNameEn] = useState('');
  const [phone, setPhone] = useState('');
  const [limit, setLimit] = useState('5000.0000');

  const { data } = useQuery({
    queryKey: ['crm-customers'],
    queryFn: () => apiFetch<{ items: CustomerRow[] }>('/crm/customers?limit=200'),
  });

  const createCust = useMutation({
    mutationFn: () =>
      apiFetch('/crm/customers', {
        method: 'POST',
        body: JSON.stringify({ name_en: nameEn, phone, credit_limit_base: limit }),
      }),
    onSuccess: () => {
      setNameEn('');
      setPhone('');
      qc.invalidateQueries({ queryKey: ['crm-customers'] });
    },
  });

  return (
    <ErpShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-bold">CRM & Customers (M05)</h1>
          <p className="text-xs text-muted-foreground">Duplicate Detection, Credit Limits, Payment Terms & Statements</p>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            createCust.mutate();
          }}
          className="grid gap-3 rounded-xl border border-border bg-card p-4 sm:grid-cols-4"
        >
          <input value={nameEn} onChange={(e) => setNameEn(e.target.value)} placeholder="Customer Name (EN)" required className="rounded border border-border bg-background px-2.5 py-1.5 text-xs" />
          <input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="Phone (+855 ...)" className="rounded border border-border bg-background px-2.5 py-1.5 text-xs" />
          <input value={limit} onChange={(e) => setLimit(e.target.value)} placeholder="Credit Limit ($)" className="rounded border border-border bg-background px-2.5 py-1.5 text-xs" />
          <button type="submit" className="rounded bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground">
            + Create Customer
          </button>
        </form>

        <DataTable columns={columns} data={data?.items || []} />
      </div>
    </ErpShell>
  );
}
