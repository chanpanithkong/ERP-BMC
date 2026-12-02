'use client';

import { useQuery } from '@tanstack/react-query';
import { QrCode, RefreshCw, ShoppingCart, Trash2, Wifi, WifiOff } from 'lucide-react';
import { useEffect, useState } from 'react';
import { ErpShell } from '@/components/ErpShell';
import { apiFetch } from '@/lib/api';
import {
  clearSyncedPosOrders,
  enqueueOfflinePosOrder,
  listQueuedPosOrders,
  OfflinePosOrder,
} from '@/lib/pos-offline';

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
    setStatusMsg(`Shift ${res.shift_no} opened.`);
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

  const handleBarcodeSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const match = productsData?.items.find(
      (p) => p.barcode === barcodeInput.trim() || p.sku.toLowerCase() === barcodeInput.trim().toLowerCase()
    );
    if (match) {
      addProductToCart(match);
      setBarcodeInput('');
    } else {
      setStatusMsg(`Barcode/SKU not found: ${barcodeInput}`);
    }
  };

  const subtotalUsd = cart.reduce((acc, c) => acc + Number(c.product.sales_price) * c.qty, 0);
  const taxUsd = subtotalUsd * 0.1;
  const totalUsd = subtotalUsd + taxUsd;
  const totalKhr = Math.round((totalUsd * fxRate) / 100) * 100;

  const checkout = async () => {
    if (!shiftId || cart.length === 0) {
      setStatusMsg('Open a POS shift and add items to cart first.');
      return;
    }
    const order: OfflinePosOrder = {
      client_uuid: crypto.randomUUID(),
      shift_id: shiftId,
      fx_rate_usd_khr: String(fxRate),
      paid_usd: paidUsd || String(totalUsd.toFixed(4)),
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
      setStatusMsg(`Receipt ${res.synced[0].doc_no} posted! Change: $${res.synced[0].change_usd}`);
    } catch {
      await enqueueOfflinePosOrder(order);
      const q = await listQueuedPosOrders();
      setOfflineQueue(q);
      setCart([]);
      setStatusMsg(`Offline: Order queued in IndexedDB (${q.length} pending sync).`);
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
    setStatusMsg(`Synced ${res.synced.length} offline POS orders idempotently!`);
  };

  return (
    <ErpShell>
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold">POS Checkout Terminal (USD / KHR / KHQR)</h1>
            <p className="text-xs text-muted-foreground">80mm ESC/POS Receipt • IndexedDB 72h Offline Resilience</p>
          </div>
          <div className="flex items-center gap-2">
            <span
              className={`flex items-center gap-1 rounded-full px-3 py-1 text-xs font-semibold ${
                isOnline ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'
              }`}
            >
              {isOnline ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
              {isOnline ? 'Online' : 'Offline Mode'}
            </span>
            {offlineQueue.length > 0 && (
              <button
                onClick={syncOfflineQueue}
                className="flex items-center gap-1 rounded-md bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white"
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Sync {offlineQueue.length} Queued
              </button>
            )}
            {!shiftId && (
              <button onClick={openShift} className="rounded-md bg-primary px-3 py-1.5 text-xs font-semibold text-primary-foreground">
                Open Shift ($100 Float)
              </button>
            )}
          </div>
        </div>

        {statusMsg && <div className="rounded-md border border-sky-300 bg-sky-50 px-3 py-2 text-xs text-sky-900">{statusMsg}</div>}

        <div className="grid gap-6 lg:grid-cols-3">
          {/* Product Catalog + Barcode */}
          <div className="space-y-4 lg:col-span-2">
            <form onSubmit={handleBarcodeSubmit} className="flex gap-2">
              <input
                value={barcodeInput}
                onChange={(e) => setBarcodeInput(e.target.value)}
                placeholder="Scan Barcode (e.g., 884710000001) or enter SKU..."
                className="flex-1 rounded-md border border-border bg-card px-3 py-2 text-sm outline-none focus:border-primary"
              />
              <button type="submit" className="rounded-md bg-primary px-4 py-2 text-xs font-semibold text-primary-foreground">
                Add
              </button>
            </form>

            <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-3">
              {productsData?.items.map((p) => (
                <button
                  key={p.id}
                  onClick={() => addProductToCart(p)}
                  className="rounded-lg border border-border bg-card p-3 text-left transition hover:border-primary"
                >
                  <div className="text-[11px] font-mono text-muted-foreground">{p.sku}</div>
                  <div className="mt-1 text-sm font-semibold">{p.name_en}</div>
                  <div className="text-xs text-muted-foreground">{p.name_km}</div>
                  <div className="mt-2 text-sm font-bold text-primary">${Number(p.sales_price).toFixed(2)}</div>
                </button>
              ))}
            </div>
          </div>

          {/* Cart & Split Settlement */}
          <div className="flex flex-col justify-between rounded-xl border border-border bg-card p-4">
            <div>
              <h2 className="flex items-center gap-2 text-sm font-bold">
                <ShoppingCart className="h-4 w-4 text-primary" /> Active Cart
              </h2>
              <div className="mt-3 space-y-2">
                {cart.length === 0 ? (
                  <p className="py-8 text-center text-xs text-muted-foreground">Cart is empty</p>
                ) : (
                  cart.map((c) => (
                    <div key={c.product.id} className="flex items-center justify-between border-b border-border pb-2 text-xs">
                      <div>
                        <div className="font-semibold">{c.product.name_en}</div>
                        <div className="text-muted-foreground">
                          {c.qty} × ${Number(c.product.sales_price).toFixed(2)}
                        </div>
                      </div>
                      <button
                        onClick={() => setCart((prev) => prev.filter((x) => x.product.id !== c.product.id))}
                        className="text-red-500 hover:text-red-700"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="mt-4 space-y-3 border-t border-border pt-4 text-xs">
              <div className="flex justify-between">
                <span>Subtotal</span>
                <span>${subtotalUsd.toFixed(2)}</span>
              </div>
              <div className="flex justify-between">
                <span>VAT (10%)</span>
                <span>${taxUsd.toFixed(2)}</span>
              </div>
              <div className="flex justify-between text-base font-bold">
                <span>Total</span>
                <span>
                  ${totalUsd.toFixed(2)} ({totalKhr.toLocaleString()} ៛)
                </span>
              </div>

              <div className="grid grid-cols-3 gap-2 pt-2">
                <div>
                  <label className="text-[10px] text-muted-foreground">Cash USD</label>
                  <input value={paidUsd} onChange={(e) => setPaidUsd(e.target.value)} className="w-full rounded border border-border bg-background px-2 py-1" />
                </div>
                <div>
                  <label className="text-[10px] text-muted-foreground">Cash KHR</label>
                  <input value={paidKhr} onChange={(e) => setPaidKhr(e.target.value)} className="w-full rounded border border-border bg-background px-2 py-1" />
                </div>
                <div>
                  <label className="text-[10px] text-muted-foreground">KHQR USD</label>
                  <input value={paidKhqr} onChange={(e) => setPaidKhqr(e.target.value)} className="w-full rounded border border-border bg-background px-2 py-1" />
                </div>
              </div>

              <button
                onClick={() => {
                  setPaidUsd('0');
                  setPaidKhr('0');
                  setPaidKhqr(totalUsd.toFixed(2));
                }}
                className="flex w-full items-center justify-center gap-1.5 rounded-md border border-sky-500 py-1.5 text-xs font-semibold text-sky-600 hover:bg-sky-50"
              >
                <QrCode className="h-3.5 w-3.5" /> Pay Full via KHQR / Bakong
              </button>

              <button
                onClick={checkout}
                className="w-full rounded-md bg-primary py-2.5 text-sm font-bold text-primary-foreground hover:opacity-90"
              >
                Complete Sale & Print 80mm
              </button>
            </div>
          </div>
        </div>
      </div>
    </ErpShell>
  );
}
