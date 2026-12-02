'use client';

import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  ArrowRight,
  BadgeCheck,
  Calculator,
  DollarSign,
  Package,
  RefreshCw,
  ShoppingBag,
  ShoppingCart,
  Store,
  TrendingUp,
  Wallet,
} from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useEffect, useState } from 'react';
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Section, Skeleton, StatCard } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch, getStoredUser } from '@/lib/api';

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
  monthly_trend?: Array<{ month: string; revenue: number; cogs: number; expenses: number; net_profit: number }>;
  ar_aging: Record<string, string>;
  ap_aging: Record<string, string>;
  low_stock_alerts: Array<{ sku: string; name_en: string; available: string; reorder_point: string }>;
}

export default function DashboardPage() {
  const t = useTranslations('dashboard');
  const tCommon = useTranslations('common');
  const locale = useLocale();
  const [user, setUser] = useState<ReturnType<typeof getStoredUser>>(null);
  const [selectedYear, setSelectedYear] = useState<string>('ALL');

  useEffect(() => {
    setUser(getStoredUser());
  }, []);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['dashboard-summary'],
    queryFn: () => apiFetch<DashboardSummary>('/dashboard/summary'),
  });

  const h = new Date().getHours();
  const greetKey = h < 12 ? 'morning' : h < 18 ? 'afternoon' : 'evening';

  const availableYears = Array.from(
    new Set((data?.monthly_trend ?? []).map((m) => m.month.slice(0, 4)))
  ).sort();

  const filteredTrend =
    data?.monthly_trend?.filter((m) => selectedYear === 'ALL' || m.month.startsWith(`${selectedYear}-`)) ?? [];

  const chartData =
    filteredTrend.length > 0
      ? filteredTrend.map((m) => ({
          name: selectedYear === 'ALL' ? m.month.slice(2) : m.month.slice(5),
          Revenue: m.revenue,
          Expenses: Number((m.cogs + m.expenses).toFixed(2)),
          Profit: m.net_profit,
        }))
      : data
      ? [
          {
            name: 'YTD',
            Revenue: Number(data.kpis.total_revenue),
            Expenses: Number(data.kpis.total_cogs) + Number(data.kpis.total_expenses),
            Profit: Number(data.kpis.net_profit),
          },
        ]
      : [];

  const displayName = user
    ? locale === 'km' && user.full_name_km
      ? user.full_name_km
      : user.full_name_en
    : '';

  return (
    <ErpShell>
      <Card className="relative mb-6 overflow-hidden border-primary/15 bg-gradient-to-br from-primary/[0.07] via-card to-gold/[0.06] p-6">
        <div aria-hidden className="pointer-events-none absolute -top-16 -right-16 size-56 rounded-full bg-primary/10 blur-3xl" />
        <div className="relative flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-sm text-muted-foreground">{t(greetKey)},</p>
            <h1 className="text-2xl font-semibold tracking-tight">{displayName}</h1>
            <div className="mt-1.5 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
              {user?.roles.map((r) => (
                <Badge key={r} tone="primary">
                  {r.replace('_', ' ')}
                </Badge>
              ))}
              <span>
                · {t('title')} · {t('baseCcy')}
              </span>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Link href="/pos">
              <Button variant="outline" className="bg-card/80">
                <Store /> {t('quickPos')}
              </Button>
            </Link>
            <Link href="/sales">
              <Button variant="outline" className="bg-card/80">
                <ShoppingCart /> {t('quickSales')}
              </Button>
            </Link>
            <Link href="/purchasing">
              <Button variant="outline" className="bg-card/80">
                <ShoppingBag /> {t('quickPurch')}
              </Button>
            </Link>
            <Link href="/accounting">
              <Button variant="outline" className="bg-card/80">
                <Calculator /> {t('quickGl')}
              </Button>
            </Link>
            <Button variant="ghost" size="icon" onClick={() => refetch()} aria-label={tCommon('refresh')}>
              <RefreshCw />
            </Button>
          </div>
        </div>
      </Card>

      {error && (
        <Alert tone="danger" title={t('loadError')} className="mb-4">
          {(error as Error).message}
        </Alert>
      )}

      {isLoading && !data ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
          {Array.from({ length: 5 }).map((_, i) => (
            <Skeleton key={i} className="h-28 rounded-xl" />
          ))}
        </div>
      ) : (
        data && (
          <div className="space-y-4">
            <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
              <StatCard
                icon={TrendingUp}
                label={t('revenue')}
                value={`$${Number(data.kpis.total_revenue).toLocaleString(undefined, { minimumFractionDigits: 2 })}`}
                hint={t('revenueHint')}
                tone="default"
              />
              <StatCard
                icon={DollarSign}
                label={t('netProfit')}
                value={`$${Number(data.kpis.net_profit).toLocaleString(undefined, { minimumFractionDigits: 2 })}`}
                hint={t('netProfitHint')}
                tone="gold"
              />
              <StatCard
                icon={Wallet}
                label={t('cashBank')}
                value={`$${Number(data.kpis.cash_and_bank).toLocaleString(undefined, { minimumFractionDigits: 2 })}`}
                hint={t('cashBankHint')}
                tone="info"
              />
              <StatCard
                icon={Package}
                label={t('inventoryVal')}
                value={`$${Number(data.kpis.inventory_valuation).toLocaleString(undefined, { minimumFractionDigits: 2 })}`}
                hint={t('inventoryValHint')}
                tone="success"
              />
              <StatCard
                icon={BadgeCheck}
                label={t('pendingApprovals')}
                value={data.kpis.pending_approvals}
                hint={t('pendingApprovalsHint')}
                tone={data.kpis.pending_approvals > 0 ? 'warning' : 'default'}
              />
            </section>

            <div className="grid gap-4 xl:grid-cols-3">
              <Section
                title={t('perfTitle')}
                description={t('perfDesc')}
                className="xl:col-span-2"
                actions={
                  <div className="flex flex-wrap items-center gap-1.5">
                    {availableYears.length > 1 && (
                      <div className="flex items-center rounded-lg border bg-muted/40 p-0.5 text-xs">
                        <button
                          type="button"
                          onClick={() => setSelectedYear('ALL')}
                          className={`rounded-md px-2 py-1 font-medium transition-colors ${
                            selectedYear === 'ALL'
                              ? 'bg-background text-foreground shadow-xs'
                              : 'text-muted-foreground hover:text-foreground'
                          }`}
                        >
                          All ({availableYears.length}Y)
                        </button>
                        {availableYears.map((yr) => (
                          <button
                            key={yr}
                            type="button"
                            onClick={() => setSelectedYear(yr)}
                            className={`rounded-md px-2 py-1 font-medium tabular transition-colors ${
                              selectedYear === yr
                                ? 'bg-background text-foreground shadow-xs'
                                : 'text-muted-foreground hover:text-foreground'
                            }`}
                          >
                            {yr}
                          </button>
                        ))}
                      </div>
                    )}
                    <Link href="/reports">
                      <Button variant="ghost" size="sm">
                        {t('allReports')} <ArrowRight className="size-3.5" />
                      </Button>
                    </Link>
                  </div>
                }
              >
                <div className="h-64 w-full pt-2">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={chartData}>
                      <CartesianGrid strokeDasharray="3 3" strokeOpacity={0.2} />
                      <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                      <YAxis tick={{ fontSize: 12 }} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="Revenue" fill="var(--chart-1)" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="Expenses" fill="var(--chart-4)" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="Profit" fill="var(--chart-2)" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </Section>

              <Section title={`${t('arAging')} & ${t('apAging')}`} description={t('agingDesc')}>
                <div className="space-y-3 text-sm">
                  <div className="flex items-center justify-between rounded-lg border bg-muted/40 px-3.5 py-2.5">
                    <span className="text-muted-foreground">{t('openAr')}</span>
                    <span className="font-semibold text-primary tabular">
                      ${Number(data.ar_aging.total || 0).toFixed(2)}
                    </span>
                  </div>
                  <div className="flex items-center justify-between rounded-lg border bg-muted/40 px-3.5 py-2.5">
                    <span className="text-muted-foreground">{t('openAp')}</span>
                    <span className="font-semibold text-warning tabular">
                      ${Number(data.ap_aging.total || 0).toFixed(2)}
                    </span>
                  </div>

                  <div className="pt-2">
                    <h3 className="mb-2 flex items-center gap-1.5 text-xs font-semibold tracking-wider text-muted-foreground uppercase">
                      <AlertTriangle className="size-3.5 text-warning" />
                      {t('lowStock')}
                    </h3>
                    {data.low_stock_alerts.length === 0 ? (
                      <p className="rounded-lg border border-dashed px-3 py-4 text-center text-xs text-muted-foreground">
                        {t('lowStockEmpty')}
                      </p>
                    ) : (
                      <ul className="space-y-1.5 text-xs">
                        {data.low_stock_alerts.map((item) => (
                          <li
                            key={item.sku}
                            className="flex items-center justify-between rounded-lg border bg-danger-soft/40 px-3 py-2"
                          >
                            <span className="truncate font-medium">
                              {item.sku} — {item.name_en}
                            </span>
                            <Badge tone="danger" className="tabular">
                              {Number(item.available).toFixed(0)} {t('left')}
                            </Badge>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>
              </Section>
            </div>
          </div>
        )
      )}
    </ErpShell>
  );
}
