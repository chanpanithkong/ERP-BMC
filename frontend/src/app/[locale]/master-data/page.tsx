'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { BookOpen } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, NativeSelect, PageHeader } from '@/components/ui/primitives';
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

interface BrandRow {
  id: string;
  code: string;
  name_en: string;
}

interface PriceListRow {
  id: string;
  name_en: string;
  currency: string;
  customer_tier: string;
  valid_from: string;
}

interface UomRow {
  id: string;
  code: string;
  name_en: string;
}

interface UomConvRow {
  id: string;
  from_uom_id: string;
  to_uom_id: string;
  factor: string;
}

export default function MasterDataPage() {
  const isKm = useLocale() === 'km';
  const t = useTranslations('pages.masterData');
  const qc = useQueryClient();
  const [sku, setSku] = useState('');
  const [nameEn, setNameEn] = useState('');
  const [nameKm, setNameKm] = useState('');
  const [price, setPrice] = useState('100.0000');
  const [costing, setCosting] = useState('WAC');
  const [brandCode, setBrandCode] = useState('');
  const [brandName, setBrandName] = useState('');
  const [plName, setPlName] = useState('');
  const [plTier, setPlTier] = useState('VIP');
  const [fromUomId, setFromUomId] = useState('');
  const [toUomId, setToUomId] = useState('');
  const [uomFactor, setUomFactor] = useState('12.000000');

  const { data } = useQuery({
    queryKey: ['mdm-products'],
    queryFn: () => apiFetch<{ items: ProductRow[] }>('/mdm/products?limit=200'),
  });
  const { data: brands } = useQuery({ queryKey: ['mdm-brands'], queryFn: () => apiFetch<BrandRow[]>('/mdm/brands') });
  const { data: priceLists } = useQuery({ queryKey: ['mdm-price-lists'], queryFn: () => apiFetch<PriceListRow[]>('/mdm/price-lists') });
  const { data: uoms } = useQuery({ queryKey: ['mdm-uoms'], queryFn: () => apiFetch<UomRow[]>('/mdm/uoms') });
  const { data: uomConvs } = useQuery({ queryKey: ['mdm-uom-convs'], queryFn: () => apiFetch<UomConvRow[]>('/mdm/uom-conversions') });

  const createUomConv = useMutation({
    mutationFn: () =>
      apiFetch('/mdm/uom-conversions', {
        method: 'POST',
        body: JSON.stringify({
          from_uom_id: fromUomId || uoms?.[0]?.id,
          to_uom_id: toUomId || uoms?.[1]?.id || uoms?.[0]?.id,
          factor: uomFactor,
        }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['mdm-uom-convs'] }),
  });

  const createBrand = useMutation({
    mutationFn: () => apiFetch('/mdm/brands', { method: 'POST', body: JSON.stringify({ code: brandCode, name_en: brandName }) }),
    onSuccess: () => {
      setBrandCode('');
      setBrandName('');
      qc.invalidateQueries({ queryKey: ['mdm-brands'] });
    },
  });

  const createPriceList = useMutation({
    mutationFn: () =>
      apiFetch('/mdm/price-lists', {
        method: 'POST',
        body: JSON.stringify({ name_en: plName, customer_tier: plTier, valid_from: new Date().toISOString().slice(0, 10), items: [] }),
      }),
    onSuccess: () => {
      setPlName('');
      qc.invalidateQueries({ queryKey: ['mdm-price-lists'] });
    },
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
    { accessorKey: 'sku', header: isKm ? 'កូដ SKU' : 'SKU', cell: ({ row }) => <span className="font-mono font-semibold">{row.original.sku}</span> },
    { accessorKey: 'barcode', header: isKm ? 'បាកូដ' : 'Barcode' },
    { accessorKey: 'name_en', header: t('nameEnPlaceholder') },
    { accessorKey: 'name_km', header: t('nameKmPlaceholder') },
    { accessorKey: 'costing_method', header: 'FIFO/LIFO/WAC', cell: ({ row }) => <Badge tone="primary">{row.original.costing_method}</Badge> },
    { accessorKey: 'sales_price', header: t('pricePlaceholder'), cell: ({ row }) => <span className="tabular">${Number(row.original.sales_price).toFixed(2)}</span> },
    { accessorKey: 'standard_cost', header: isKm ? 'ថ្លៃដើមស្តង់ដារ' : 'Std Cost' },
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
              <option value="LIFO">LIFO</option>
            </NativeSelect>
            <Button type="submit">{t('addSku')}</Button>
          </form>
        </Card>

        <DataTable columns={columns} data={data?.items || []} searchPlaceholder={t('searchPlaceholder')} />

        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader><CardTitle className="khmer-safe">{isKm ? 'ម៉ាកយីហោ និងក្រុមហ៊ុនផលិត' : 'Brands & Manufacturers'}</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  createBrand.mutate();
                }}
                className="flex flex-wrap gap-2"
              >
                <Input value={brandCode} onChange={(e) => setBrandCode(e.target.value)} placeholder={isKm ? 'កូដ (ឧ. HP)' : 'Code (e.g. HP)'} required className="w-32" />
                <Input value={brandName} onChange={(e) => setBrandName(e.target.value)} placeholder={isKm ? 'ឈ្មោះម៉ាកយីហោ' : 'Brand Name'} required className="flex-1" />
                <Button type="submit" size="sm">{isKm ? '+ បន្ថែមម៉ាក' : 'Add Brand'}</Button>
              </form>
              <div className="space-y-1.5 text-xs">
                {(brands || []).map((b) => (
                  <div key={b.id} className="flex items-center justify-between rounded border px-2.5 py-1.5">
                    <span className="font-mono font-medium">{b.code}</span>
                    <span>{b.name_en}</span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle className="khmer-safe">{isKm ? 'បញ្ជីតម្លៃអតិថិជន' : 'Customer Price Lists'}</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  createPriceList.mutate();
                }}
                className="flex flex-wrap gap-2"
              >
                <Input value={plName} onChange={(e) => setPlName(e.target.value)} placeholder={isKm ? 'ឈ្មោះបញ្ជីតម្លៃ' : 'Price List Name'} required className="flex-1" />
                <NativeSelect value={plTier} onChange={(e) => setPlTier(e.target.value)} className="w-32">
                  <option value="STANDARD">STANDARD</option>
                  <option value="VIP">VIP</option>
                  <option value="WHOLESALE">WHOLESALE</option>
                </NativeSelect>
                <Button type="submit" size="sm">{isKm ? '+ បន្ថែមបញ្ជីតម្លៃ' : 'Add Price List'}</Button>
              </form>
              <div className="space-y-1.5 text-xs">
                {(priceLists || []).map((p) => (
                  <div key={p.id} className="flex items-center justify-between rounded border px-2.5 py-1.5">
                    <span className="font-medium">{p.name_en}</span>
                    <div className="flex items-center gap-2">
                      <Badge tone="info">{p.customer_tier}</Badge>
                      <span className="font-mono text-muted-foreground">{p.currency}</span>
                    </div>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader><CardTitle className="khmer-safe">{isKm ? 'ការបម្លែងឯកតាវាស់វែង (UoM)' : 'Unit of Measure (UoM) Conversions'}</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                createUomConv.mutate();
              }}
              className="grid gap-2 sm:grid-cols-4"
            >
              <NativeSelect value={fromUomId || uoms?.[0]?.id || ''} onChange={(e) => setFromUomId(e.target.value)}>
                {(uoms || []).map((u) => <option key={u.id} value={u.id}>{isKm ? 'ពី៖' : 'From:'} {u.code} ({u.name_en})</option>)}
              </NativeSelect>
              <NativeSelect value={toUomId || uoms?.[1]?.id || uoms?.[0]?.id || ''} onChange={(e) => setToUomId(e.target.value)}>
                {(uoms || []).map((u) => <option key={u.id} value={u.id}>{isKm ? 'ទៅ៖' : 'To:'} {u.code} ({u.name_en})</option>)}
              </NativeSelect>
              <Input value={uomFactor} onChange={(e) => setUomFactor(e.target.value)} placeholder={isKm ? 'មេគុណ (ឧ. 12)' : 'Factor (e.g. 12)'} required />
              <Button type="submit" size="sm" disabled={!uoms?.length}>{isKm ? '+ បន្ថែមការបម្លែង' : 'Add Conversion'}</Button>
            </form>
            <div className="grid gap-2 sm:grid-cols-3 text-xs">
              {(uomConvs || []).map((c) => {
                const fromCode = uoms?.find((u) => u.id === c.from_uom_id)?.code || c.from_uom_id.slice(0, 6);
                const toCode = uoms?.find((u) => u.id === c.to_uom_id)?.code || c.to_uom_id.slice(0, 6);
                return (
                  <div key={c.id} className="flex items-center justify-between rounded border px-2.5 py-1.5 font-mono">
                    <span>1 {fromCode} = {c.factor} {toCode}</span>
                  </div>
                );
              })}
            </div>
          </CardContent>
        </Card>
      </div>
    </ErpShell>
  );
}
