'use client';

import { useQuery } from '@tanstack/react-query';
import { AlertTriangle, CheckCircle2, DollarSign, Package, TrendingUp, Wallet } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { ErpShell } from '@/components/ErpShell';
import { apiFetch } from '@/lib/api';

interface DashboardSummary {
  kpis: {
    total_revenue: string;
    total_cogs: string;
    total_expenses: string;
    net_profit: string;
    cash_and_bank: string;
    inventory_valuation: string;
    pending_approvals: number;
  };
  ar_aging: Record<string, string>;
  ap_aging: Record<string, string>;
  low_stock_alerts: Array<{ sku: string; name_en: string; available: string; reorder_point: string }>;
}

export default function DashboardPage() {
  const t = useTranslations('dashboard');
  const { data, isLoading, error } = useQuery({
    queryKey: ['dashboard-summary'],
    queryFn: () => apiFetch<DashboardSummary>('/dashboard/summary'),
  });

  const chartData = data
    ? [
        { name: 'Revenue', amount: Number(data.kpis.total_revenue) },
        { name: 'COGS', amount: Number(data.kpis.total_cogs) },
        { name: 'Expenses', amount: Number(data.kpis.total_expenses) },
        { name: 'Net Profit', amount: Number(data.kpis.net_profit) },
      ]
    : [];

  return (
    <ErpShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-bold">{t('title')}</h1>
          <p className="text-xs text-muted-foreground">Real-time GL, Perpetual Inventory & Aging Telemetry (USD Base)</p>
        </div>

        {isLoading && <div className="h-32 animate-pulse rounded-lg bg-muted" />}
        {error && (
          <div className="rounded-lg border border-red-300 bg-red-50 p-4 text-xs text-red-700">
            {(error as Error).message}
          </div>
        )}

        {data && (
          <>
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
              <KpiCard icon={TrendingUp} label={t('revenue')} value={`$${Number(data.kpis.total_revenue).toLocaleString()}`} />
              <KpiCard icon={DollarSign} label={t('netProfit')} value={`$${Number(data.kpis.net_profit).toLocaleString()}`} />
              <KpiCard icon={Wallet} label={t('cashBank')} value={`$${Number(data.kpis.cash_and_bank).toLocaleString()}`} />
              <KpiCard icon={Package} label={t('inventoryVal')} value={`$${Number(data.kpis.inventory_valuation).toLocaleString()}`} />
              <KpiCard icon={CheckCircle2} label={t('pendingApprovals')} value={String(data.kpis.pending_approvals)} />
            </div>

            <div className="grid gap-6 lg:grid-cols-3">
              <div className="rounded-xl border border-border bg-card p-4 lg:col-span-2">
                <h2 className="mb-4 text-sm font-semibold">Financial Performance Breakdown</h2>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData}>
                      <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                      <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Bar dataKey="amount" fill="#0284c7" radius={[6, 6, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="space-y-4 rounded-xl border border-border bg-card p-4">
                <h2 className="text-sm font-semibold">{t('arAging')} & {t('apAging')}</h2>
                <div className="space-y-2 text-xs">
                  <div className="flex justify-between rounded bg-muted/60 p-2">
                    <span>Open AR Total</span>
                    <span className="font-bold text-sky-600">${Number(data.ar_aging.total || 0).toFixed(2)}</span>
                  </div>
                  <div className="flex justify-between rounded bg-muted/60 p-2">
                    <span>Open AP Total</span>
                    <span className="font-bold text-amber-600">${Number(data.ap_aging.total || 0).toFixed(2)}</span>
                  </div>
                </div>

                <h3 className="pt-2 text-xs font-semibold flex items-center gap-1.5">
                  <AlertTriangle className="h-3.5 w-3.5 text-amber-500" />
                  {t('lowStock')}
                </h3>
                {data.low_stock_alerts.length === 0 ? (
                  <p className="text-xs text-muted-foreground">All SKU stock levels healthy.</p>
                ) : (
                  <ul className="space-y-1.5 text-xs">
                    {data.low_stock_alerts.map((item) => (
                      <li key={item.sku} className="flex justify-between rounded border border-border px-2 py-1">
                        <span>{item.sku} — {item.name_en}</span>
                        <span className="font-semibold text-red-500">{Number(item.available).toFixed(0)}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </>
        )}
      </div>
    </ErpShell>
  );
}

function KpiCard({ icon: Icon, label, value }: { icon: React.ElementType; label: string; value: string }) {
  return (
    <div className="rounded-xl border border-border bg-card p-4">
      <div className="flex items-center justify-between text-muted-foreground">
        <span className="text-xs font-medium">{label}</span>
        <Icon className="h-4 w-4 text-primary" />
      </div>
      <p className="mt-2 text-xl font-bold tracking-tight">{value}</p>
    </div>
  );
}
