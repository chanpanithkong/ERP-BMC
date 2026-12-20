'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { BookOpen, Plus } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, Modal, NativeSelect, PageHeader } from '@/components/ui/primitives';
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
  const [skuModalOpen, setSkuModalOpen] = useState(false);
  const [brandModalOpen, setBrandModalOpen] = useState(false);
  const [plModalOpen, setPlModalOpen] = useState(false);
  const [uomModalOpen, setUomModalOpen] = useState(false);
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
        <PageHeader
          icon={BookOpen}
          title={t('title')}
          description={t('desc')}
          actions={
            <Button onClick={() => setSkuModalOpen(true)}>
              <Plus className="size-4" />
              {t('addSku')}
            </Button>
          }
        />

        <Modal open={skuModalOpen} onClose={() => setSkuModalOpen(false)} title={t('addSku')} size="lg">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createProd.mutate(undefined, { onSuccess: () => setSkuModalOpen(false) });
            }}
            className="grid gap-4 sm:grid-cols-2"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{t('skuPlaceholder')} *</label>
              <Input value={sku} onChange={(e) => setSku(e.target.value)} placeholder={t('skuPlaceholder')} required />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">FIFO / LIFO / WAC</label>
              <NativeSelect value={costing} onChange={(e) => setCosting(e.target.value)}>
                <option value="WAC">WAC</option>
                <option value="FIFO">FIFO</option>
                <option value="LIFO">LIFO</option>
              </NativeSelect>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{t('nameEnPlaceholder')} *</label>
              <Input value={nameEn} onChange={(e) => setNameEn(e.target.value)} placeholder={t('nameEnPlaceholder')} required />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{t('nameKmPlaceholder')}</label>
              <Input value={nameKm} onChange={(e) => setNameKm(e.target.value)} placeholder={t('nameKmPlaceholder')} />
            </div>
            <div className="space-y-1.5 sm:col-span-2">
              <label className="text-xs font-medium text-muted-foreground">{t('pricePlaceholder')} (USD)</label>
              <Input type="number" step="any" value={price} onChange={(e) => setPrice(e.target.value)} placeholder={t('pricePlaceholder')} required />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4 sm:col-span-2">
              <Button type="button" variant="outline" onClick={() => setSkuModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={createProd.isPending}>{t('addSku')}</Button>
            </div>
          </form>
        </Modal>

        <Modal open={brandModalOpen} onClose={() => setBrandModalOpen(false)} title={isKm ? 'បន្ថែមម៉ាកយីហោ' : 'Add Brand / Manufacturer'} size="md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createBrand.mutate(undefined, { onSuccess: () => setBrandModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'កូដម៉ាក' : 'Brand Code'} *</label>
              <Input value={brandCode} onChange={(e) => setBrandCode(e.target.value)} placeholder="HP" required />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ឈ្មោះម៉ាកយីហោ' : 'Brand Name'} *</label>
              <Input value={brandName} onChange={(e) => setBrandName(e.target.value)} placeholder="Hewlett-Packard" required />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setBrandModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit">{isKm ? '+ បន្ថែមម៉ាក' : 'Add Brand'}</Button>
            </div>
          </form>
        </Modal>

        <Modal open={plModalOpen} onClose={() => setPlModalOpen(false)} title={isKm ? 'បន្ថែមបញ្ជីតម្លៃអតិថិជន' : 'Add Customer Price List'} size="md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createPriceList.mutate(undefined, { onSuccess: () => setPlModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ឈ្មោះបញ្ជីតម្លៃ' : 'Price List Name'} *</label>
              <Input value={plName} onChange={(e) => setPlName(e.target.value)} placeholder="VIP 2026 Tier" required />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'កម្រិតអតិថិជន' : 'Customer Tier'}</label>
              <NativeSelect value={plTier} onChange={(e) => setPlTier(e.target.value)}>
                <option value="STANDARD">STANDARD</option>
                <option value="VIP">VIP</option>
                <option value="WHOLESALE">WHOLESALE</option>
              </NativeSelect>
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setPlModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit">{isKm ? '+ បន្ថែមបញ្ជីតម្លៃ' : 'Add Price List'}</Button>
            </div>
          </form>
        </Modal>

        <Modal open={uomModalOpen} onClose={() => setUomModalOpen(false)} title={isKm ? 'បន្ថែមការបម្លែង UoM' : 'Add UoM Conversion'} size="md">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createUomConv.mutate(undefined, { onSuccess: () => setUomModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ពីឯកតា' : 'From UoM'}</label>
                <NativeSelect value={fromUomId || uoms?.[0]?.id || ''} onChange={(e) => setFromUomId(e.target.value)}>
                  {(uoms || []).map((u) => <option key={u.id} value={u.id}>{u.code} ({u.name_en})</option>)}
                </NativeSelect>
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">{isKm ? 'ទៅឯកតា' : 'To UoM'}</label>
                <NativeSelect value={toUomId || uoms?.[1]?.id || uoms?.[0]?.id || ''} onChange={(e) => setToUomId(e.target.value)}>
                  {(uoms || []).map((u) => <option key={u.id} value={u.id}>{u.code} ({u.name_en})</option>)}
                </NativeSelect>
              </div>
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'មេគុណ' : 'Conversion Factor'} *</label>
              <Input type="number" step="any" value={uomFactor} onChange={(e) => setUomFactor(e.target.value)} placeholder="12" required />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setUomModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={!uoms?.length}>{isKm ? '+ បន្ថែមការបម្លែង' : 'Add Conversion'}</Button>
            </div>
          </form>
        </Modal>

        <DataTable columns={columns} data={data?.items || []} searchPlaceholder={t('searchPlaceholder')} />

        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <CardTitle className="khmer-safe">{isKm ? 'ម៉ាកយីហោ និងក្រុមហ៊ុនផលិត' : 'Brands & Manufacturers'}</CardTitle>
              <Button size="sm" variant="outline" onClick={() => setBrandModalOpen(true)}>
                <Plus className="size-3.5" /> {isKm ? 'បន្ថែមម៉ាក' : 'Add Brand'}
              </Button>
            </CardHeader>
            <CardContent className="space-y-3">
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
            <CardHeader className="flex-row items-center justify-between space-y-0">
              <CardTitle className="khmer-safe">{isKm ? 'បញ្ជីតម្លៃអតិថិជន' : 'Customer Price Lists'}</CardTitle>
              <Button size="sm" variant="outline" onClick={() => setPlModalOpen(true)}>
                <Plus className="size-3.5" /> {isKm ? 'បន្ថែមបញ្ជីតម្លៃ' : 'Add Price List'}
              </Button>
            </CardHeader>
            <CardContent className="space-y-3">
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
          <CardHeader className="flex-row items-center justify-between space-y-0">
            <CardTitle className="khmer-safe">{isKm ? 'ការបម្លែងឯកតាវាស់វែង (UoM)' : 'Unit of Measure (UoM) Conversions'}</CardTitle>
            <Button size="sm" variant="outline" disabled={!uoms?.length} onClick={() => setUomModalOpen(true)}>
              <Plus className="size-3.5" /> {isKm ? 'បន្ថែមការបម្លែង' : 'Add Conversion'}
            </Button>
          </CardHeader>
          <CardContent className="space-y-3">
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
