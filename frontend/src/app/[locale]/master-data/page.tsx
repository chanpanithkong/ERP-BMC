'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { BookOpen } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Badge, Button, Card, Input, NativeSelect, PageHeader } from '@/components/ui/primitives';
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

export default function MasterDataPage() {
  const t = useTranslations('pages.masterData');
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

  const columns: ColumnDef<ProductRow>[] = [
    { accessorKey: 'sku', header: 'SKU', cell: ({ row }) => <span className="font-mono font-semibold">{row.original.sku}</span> },
    { accessorKey: 'barcode', header: 'Barcode' },
    { accessorKey: 'name_en', header: t('nameEnPlaceholder') },
    { accessorKey: 'name_km', header: t('nameKmPlaceholder') },
    { accessorKey: 'costing_method', header: 'FIFO/WAC', cell: ({ row }) => <Badge tone="primary">{row.original.costing_method}</Badge> },
    { accessorKey: 'sales_price', header: t('pricePlaceholder'), cell: ({ row }) => <span className="tabular">${Number(row.original.sales_price).toFixed(2)}</span> },
    { accessorKey: 'standard_cost', header: 'Std Cost' },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader icon={BookOpen} title={t('title')} description={t('desc')} />

        <Card className="p-4">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createProd.mutate();
            }}
            className="grid gap-3 sm:grid-cols-6"
          >
            <Input value={sku} onChange={(e) => setSku(e.target.value)} placeholder={t('skuPlaceholder')} required />
            <Input value={nameEn} onChange={(e) => setNameEn(e.target.value)} placeholder={t('nameEnPlaceholder')} required />
            <Input value={nameKm} onChange={(e) => setNameKm(e.target.value)} placeholder={t('nameKmPlaceholder')} />
            <Input value={price} onChange={(e) => setPrice(e.target.value)} placeholder={t('pricePlaceholder')} />
            <NativeSelect value={costing} onChange={(e) => setCosting(e.target.value)}>
              <option value="WAC">WAC</option>
              <option value="FIFO">FIFO</option>
            </NativeSelect>
            <Button type="submit">{t('addSku')}</Button>
          </form>
        </Card>

        <DataTable columns={columns} data={data?.items || []} searchPlaceholder={t('searchPlaceholder')} />
      </div>
    </ErpShell>
  );
}
