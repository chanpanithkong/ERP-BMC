'use client';

import { useQuery } from '@tanstack/react-query';
import { QrCode, RefreshCw, ShoppingCart, Store, Trash2, Wifi, WifiOff } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useEffect, useState } from 'react';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, PageHeader } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';
import {
  clearSyncedPosOrders,
  enqueueOfflinePosOrder,
  listQueuedPosOrders,
  OfflinePosOrder,
} from '@/lib/pos-offline';
import { useBarcodeScanner } from '@/lib/use-barcode-scanner';

interface ProductItem {
  id: string;
  sku: string;
  barcode: string;
  name_en: string;
  name_km: string;
  sales_price: string;
}

interface CartLine {
  product: ProductItem;
  qty: number;
}

export default function PosTerminalPage() {
  const t = useTranslations('pages.pos');
  const tCommon = useTranslations('common');
  const locale = useLocale();
  const [shiftId, setShiftId] = useState<string>('');
  const [terminalId, setTerminalId] = useState<string>('');
  const [barcodeInput, setBarcodeInput] = useState('');
  const [cart, setCart] = useState<CartLine[]>([]);
  const [paidUsd, setPaidUsd] = useState('0');
  const [paidKhr, setPaidKhr] = useState('0');
  const [paidKhqr, setPaidKhqr] = useState('0');
  const [fxRate] = useState(4050);
  const [isOnline, setIsOnline] = useState(true);
  const [offlineQueue, setOfflineQueue] = useState<OfflinePosOrder[]>([]);
  const [statusMsg, setStatusMsg] = useState<string>('');

  const { data: productsData } = useQuery({
    queryKey: ['pos-products'],
    queryFn: () => apiFetch<{ items: ProductItem[] }>('/mdm/products?limit=100'),
  });

  const { data: terminals } = useQuery({
    queryKey: ['pos-terminals'],
    queryFn: () => apiFetch<Array<{ id: string; code: string; name: string }>>('/pos/terminals'),
  });

  const { data: shifts } = useQuery({
    queryKey: ['pos-shifts'],
    queryFn: () => apiFetch<Array<{ id: string; shift_no: string; expected_cash_usd: string; status: string }>>('/pos/shifts'),
  });

  const { data: posOrders } = useQuery({
    queryKey: ['pos-orders-list'],
    queryFn: () => apiFetch<Array<{ id: string; doc_no: string; total_usd: string; paid_khqr_usd: string; status: string }>>('/pos/orders'),
  });

  useEffect(() => {
    if (terminals && terminals[0] && !terminalId) {
      setTerminalId(terminals[0].id);
    }
  }, [terminals, terminalId]);

  useEffect(() => {
    const updateOnline = () => setIsOnline(navigator.onLine);
    updateOnline();
    window.addEventListener('online', updateOnline);
    window.addEventListener('offline', updateOnline);
    listQueuedPosOrders().then(setOfflineQueue).catch(() => {});
    return () => {
      window.removeEventListener('online', updateOnline);
      window.removeEventListener('offline', updateOnline);
    };
  }, []);

  const openShift = async () => {
    if (!terminalId) return;
    const res = await apiFetch<{ id: string; shift_no: string }>('/pos/shifts/open', {
      method: 'POST',
      body: JSON.stringify({ terminal_id: terminalId, opening_float_usd: '100.0000', opening_float_khr: '200000.00' }),
    });
    setShiftId(res.id);
    setStatusMsg(`${res.shift_no} ($100.00 + 200,000 ៛)`);
  };

  const addProductToCart = (prod: ProductItem) => {
    setCart((prev) => {
      const existing = prev.find((c) => c.product.id === prod.id);
      if (existing) {
        return prev.map((c) => (c.product.id === prod.id ? { ...c, qty: c.qty + 1 } : c));
      }
      return [...prev, { product: prod, qty: 1 }];
    });
  };

  const processScannedCode = (rawCode: string) => {
    const code = rawCode.trim();
    if (!code) return;
    const match = productsData?.items.find(
      (p) => p.barcode === code || p.sku.toLowerCase() === code.toLowerCase()
    );
    if (match) {
      addProductToCart(match);
      setBarcodeInput('');
      setStatusMsg(locale === 'km' ? `ស្កេនបាកូដបានជោគជ័យ: ${match.sku}` : `Scanned: ${match.sku} — ${match.name_en}`);
    } else {
      setStatusMsg(locale === 'km' ? `រកមិនឃើញលេខកូដ: ${code}` : `SKU/Barcode not found: ${code}`);
    }
  };

  useBarcodeScanner({ onScan: processScannedCode });

  const handleBarcodeSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    processScannedCode(barcodeInput);
  };

  const subtotalUsd = cart.reduce((acc, c) => acc + Number(c.product.sales_price) * c.qty, 0);
  const taxUsd = subtotalUsd * 0.1;
  const totalUsd = subtotalUsd + taxUsd;
  const totalKhr = Math.round((totalUsd * fxRate) / 100) * 100;

  const checkout = async () => {
    if (!shiftId || cart.length === 0) {
      setStatusMsg(t('openShift'));
      return;
    }
    const order: OfflinePosOrder = {
      client_uuid: crypto.randomUUID(),
      shift_id: shiftId,
      fx_rate_usd_khr: String(fxRate),
      paid_usd: paidUsd && Number(paidUsd) > 0 ? paidUsd : String(totalUsd.toFixed(4)),
      paid_khr: paidKhr || '0',
      paid_khqr_usd: paidKhqr || '0',
      lines: cart.map((c) => ({
        product_id: c.product.id,
        qty: String(c.qty),
        unit_price_usd: c.product.sales_price,
        discount_pct: '0',
        tax_rate_pct: '10',
      })),
      queued_at: new Date().toISOString(),
    };

    try {
      if (!navigator.onLine) throw new Error('Offline');
      const res = await apiFetch<{ synced: Array<{ doc_no: string; change_usd: string }> }>('/pos/orders/sync', {
        method: 'POST',
        body: JSON.stringify({ orders: [order] }),
      });
      setCart([]);
      setStatusMsg(`${res.synced[0].doc_no} ($${res.synced[0].change_usd})`);
    } catch {
      await enqueueOfflinePosOrder(order);
      const q = await listQueuedPosOrders();
      setOfflineQueue(q);
      setCart([]);
      setStatusMsg(`IndexedDB (${q.length})`);
    }
  };

  const syncOfflineQueue = async () => {
    if (offlineQueue.length === 0) return;
    const res = await apiFetch<{ synced: Array<{ client_uuid: string }> }>('/pos/orders/sync', {
      method: 'POST',
      body: JSON.stringify({ orders: offlineQueue }),
    });
    await clearSyncedPosOrders(res.synced.map((s) => s.client_uuid));
    setOfflineQueue(await listQueuedPosOrders());
    setStatusMsg(`Synced ${res.synced.length}`);
  };

  return (
    <ErpShell>
      <div className="space-y-4">
        <PageHeader
          icon={Store}
          title={t('title')}
          description={t('desc')}
          actions={
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={isOnline ? 'success' : 'warning'} dot className="h-8 px-3 text-xs">
                {isOnline ? <Wifi className="size-3.5" /> : <WifiOff className="size-3.5" />}
                {isOnline ? t('online') : t('offline')}
              </Badge>
              <Badge tone="info" dot className="h-8 px-3 text-xs">
                {locale === 'km' ? 'ម៉ាស៊ីនស្កេន HID ត្រៀមខ្លួន (<50ms)' : 'HID Scanner Ready (<50ms)'}
              </Badge>
              {offlineQueue.length > 0 && (
                <Button variant="outline" size="sm" onClick={syncOfflineQueue}>
                  <RefreshCw /> {t('syncQueued')} ({offlineQueue.length})
                </Button>
              )}
              {!shiftId && <Button onClick={openShift}>{t('openShift')}</Button>}
            </div>
          }
        />

        {statusMsg && <Alert tone="info">{statusMsg}</Alert>}

        <div className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-4 lg:col-span-2">
            <form onSubmit={handleBarcodeSubmit} className="flex gap-2">
              <Input
                value={barcodeInput}
                onChange={(e) => setBarcodeInput(e.target.value)}
                placeholder={t('scanPlaceholder')}
                className="h-10"
              />
              <Button type="submit" className="h-10 px-6">
                {tCommon('add')}
              </Button>
            </form>

            <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-3">
              {productsData?.items.map((p) => (
                <Card
                  key={p.id}
                  onClick={() => addProductToCart(p)}
                  className="cursor-pointer p-3.5 transition-all hover:-translate-y-px hover:border-primary/40 hover:shadow-md"
                >
                  <div className="text-[11px] font-mono text-muted-foreground">{p.sku}</div>
                  <div className="mt-1 text-sm font-semibold">{locale === 'km' && p.name_km ? p.name_km : p.name_en}</div>
                  <div className="text-xs text-muted-foreground">{locale === 'km' ? p.name_en : p.name_km}</div>
                  <div className="mt-2.5 text-base font-bold text-primary tabular">${Number(p.sales_price).toFixed(2)}</div>
                </Card>
              ))}
            </div>
          </div>

          <Card className="flex flex-col justify-between p-5">
            <div>
              <h2 className="flex items-center gap-2 text-base font-semibold">
                <ShoppingCart className="size-4 text-primary" /> {t('activeCart')}
              </h2>
              <div className="mt-3 space-y-2">
                {cart.length === 0 ? (
                  <p className="py-10 text-center text-xs text-muted-foreground">{t('emptyCart')}</p>
                ) : (
                  cart.map((c) => (
                    <div key={c.product.id} className="flex items-center justify-between border-b pb-2 text-xs">
                      <div>
                        <div className="font-semibold">
                          {locale === 'km' && c.product.name_km ? c.product.name_km : c.product.name_en}
                        </div>
                        <div className="text-muted-foreground tabular">
                          {c.qty} × ${Number(c.product.sales_price).toFixed(2)}
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => setCart((prev) => prev.filter((x) => x.product.id !== c.product.id))}
                        className="cursor-pointer text-danger hover:opacity-80"
                      >
                        <Trash2 className="size-4" />
                      </button>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="mt-4 space-y-3 border-t pt-4 text-xs">
              <div className="flex justify-between">
                <span className="text-muted-foreground">{t('subtotal')}</span>
                <span className="tabular">${subtotalUsd.toFixed(2)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-muted-foreground">{t('vat')}</span>
                <span className="tabular">${taxUsd.toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-base font-semibold">
                <span>{tCommon('total')}</span>
                <span className="tabular text-primary">
                  ${totalUsd.toFixed(2)} ({totalKhr.toLocaleString()} ៛)
                </span>
              </div>

              <div className="grid grid-cols-3 gap-2 pt-2">
                <div>
                  <label className="text-[10px] text-muted-foreground">{t('cashUsd')}</label>
                  <Input value={paidUsd} onChange={(e) => setPaidUsd(e.target.value)} className="h-8 text-xs tabular" />
                </div>
                <div>
                  <label className="text-[10px] text-muted-foreground">{t('cashKhr')}</label>
                  <Input value={paidKhr} onChange={(e) => setPaidKhr(e.target.value)} className="h-8 text-xs tabular" />
                </div>
                <div>
                  <label className="text-[10px] text-muted-foreground">{t('khqrUsd')}</label>
                  <Input value={paidKhqr} onChange={(e) => setPaidKhqr(e.target.value)} className="h-8 text-xs tabular" />
                </div>
              </div>

              <Button
                type="button"
                variant="outline"
                className="w-full"
                onClick={() => {
                  setPaidUsd('0');
                  setPaidKhr('0');
                  setPaidKhqr(totalUsd.toFixed(2));
                }}
              >
                <QrCode /> {t('payKhqr')}
              </Button>

              <Button type="button" onClick={checkout} className="h-10 w-full">
                {t('completeSale')}
              </Button>
            </div>
          </Card>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card className="p-4 space-y-2">
            <h2 className="text-sm font-semibold">POS Shifts ({shifts?.length || 0})</h2>
            <div className="space-y-1.5 text-xs">
              {shifts?.slice(0, 8).map((s) => (
                <div key={s.id} className="flex items-center justify-between rounded border px-2.5 py-1.5">
                  <span className="font-mono font-medium">{s.shift_no}</span>
                  <span>Expected: ${Number(s.expected_cash_usd).toFixed(2)}</span>
                  <Badge tone={s.status === 'OPEN' ? 'success' : 'default'}>{s.status}</Badge>
                </div>
              ))}
              {!shifts?.length && <p className="text-muted-foreground">No shifts opened yet.</p>}
            </div>
          </Card>

          <Card className="p-4 space-y-2">
            <h2 className="text-sm font-semibold">Recent POS Orders ({posOrders?.length || 0})</h2>
            <div className="space-y-1.5 text-xs">
              {posOrders?.slice(0, 8).map((o) => (
                <div key={o.id} className="flex items-center justify-between rounded border px-2.5 py-1.5">
                  <span className="font-mono font-medium">{o.doc_no}</span>
                  <span>${Number(o.total_usd).toFixed(2)} (KHQR: ${Number(o.paid_khqr_usd).toFixed(2)})</span>
                  <Badge tone="success">{o.status}</Badge>
                </div>
              ))}
              {!posOrders?.length && <p className="text-muted-foreground">No synced POS receipts yet.</p>}
            </div>
          </Card>
        </div>
      </div>
    </ErpShell>
  );
}
