'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { apiFetch } from '@/lib/api';

interface ProductRow {
  id: string;
  sku: string;
  barcode: string;
  name_en: string;
  name_km: string;
  costing_method: string;
  sales_price: string;
  standard_cost: string;
}

const columns: ColumnDef<ProductRow>[] = [
  { accessorKey: 'sku', header: 'SKU' },
  { accessorKey: 'barcode', header: 'Barcode' },
  { accessorKey: 'name_en', header: 'Name (EN)' },
  { accessorKey: 'name_km', header: 'Name (KM)' },
  { accessorKey: 'costing_method', header: 'Costing' },
  { accessorKey: 'sales_price', header: 'Price ($)', cell: ({ row }) => `$${Number(row.original.sales_price).toFixed(2)}` },
  { accessorKey: 'standard_cost', header: 'Std Cost' },
];

export default function MasterDataPage() {
  const qc = useQueryClient();
  const [sku, setSku] = useState('');
  const [nameEn, setNameEn] = useState('');
  const [nameKm, setNameKm] = useState('');
  const [price, setPrice] = useState('100.0000');
  const [costing, setCosting] = useState('WAC');

  const { data } = useQuery({
    queryKey: ['mdm-products'],
    queryFn: () => apiFetch<{ items: ProductRow[] }>('/mdm/products?limit=200'),
  });

  const createProd = useMutation({
    mutationFn: () =>
      apiFetch('/mdm/products', {
        method: 'POST',
        body: JSON.stringify({
          sku,
          name_en: nameEn,
          name_km: nameKm,
          sales_price: price,
          standard_cost: '0.0000',
          costing_method: costing,
        }),
      }),
    onSuccess: () => {
      setSku('');
      setNameEn('');
      setNameKm('');
      qc.invalidateQueries({ queryKey: ['mdm-products'] });
    },
  });

  return (
    <ErpShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-bold">Master Data Management (M04)</h1>
          <p className="text-xs text-muted-foreground">Bilingual Products, Barcodes, FIFO/WAC Costing & Effective-Dated Tax/FX</p>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            createProd.mutate();
          }}
          className="grid gap-3 rounded-xl border border-border bg-card p-4 sm:grid-cols-6"
        >
          <input value={sku} onChange={(e) => setSku(e.target.value)} placeholder="SKU (e.g. MON-27)" required className="rounded border border-border bg-background px-2.5 py-1.5 text-xs" />
          <input value={nameEn} onChange={(e) => setNameEn(e.target.value)} placeholder="Name (EN)" required className="rounded border border-border bg-background px-2.5 py-1.5 text-xs" />
          <input value={nameKm} onChange={(e) => setNameKm(e.target.value)} placeholder="ឈ្មោះ (KM)" className="rounded border border-border bg-background px-2.5 py-1.5 text-xs" />
          <input value={price} onChange={(e) => setPrice(e.target.value)} placeholder="Sales Price" className="rounded border border-border bg-background px-2.5 py-1.5 text-xs" />
          <select value={costing} onChange={(e) => setCosting(e.target.value)} className="rounded border border-border bg-background px-2.5 py-1.5 text-xs">
            <option value="WAC">WAC</option>
            <option value="FIFO">FIFO</option>
          </select>
          <button type="submit" className="rounded bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground">
            + Add SKU
          </button>
        </form>

        <DataTable columns={columns} data={data?.items || []} searchPlaceholder="Search SKU, barcode, name..." />
      </div>
    </ErpShell>
  );
}
