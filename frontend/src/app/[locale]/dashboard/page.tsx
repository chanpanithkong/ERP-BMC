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
import { Donut, TrendChart } from '@/components/Charts';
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

const fmtUsd = (v: number) =>
  `$${Number(v || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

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

  const liquidityDonut = data
    ? [
        { name: t('cashBank'), value: Math.max(0, Number(data.kpis.cash_and_bank)), color: 'var(--chart-1)' },
        { name: t('inventoryVal'), value: Math.max(0, Number(data.kpis.inventory_valuation)), color: 'var(--chart-2)' },
        { name: t('openAr'), value: Math.max(0, Number(data.ar_aging.total || 0)), color: 'var(--chart-3)' },
        { name: t('openAp'), value: Math.max(0, Number(data.ap_aging.total || 0)), color: 'var(--chart-4)' },
      ].filter((d) => d.value > 0)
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
                <Badge key={r} tone="primary" dot>
                  {r.replaceAll('_', ' ')}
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
            <Button variant="ghost" size="icon" onClick={() => refetch()} tooltip={tCommon('refresh')}>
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
                value={fmtUsd(Number(data.kpis.total_revenue))}
                hint={t('revenueHint')}
                tone="default"
              />
              <StatCard
                icon={DollarSign}
                label={t('netProfit')}
                value={fmtUsd(Number(data.kpis.net_profit))}
                hint={t('netProfitHint')}
                tone="gold"
              />
              <StatCard
                icon={Wallet}
                label={t('cashBank')}
                value={fmtUsd(Number(data.kpis.cash_and_bank))}
                hint={t('cashBankHint')}
                tone="info"
              />
              <StatCard
                icon={Package}
                label={t('inventoryVal')}
                value={fmtUsd(Number(data.kpis.inventory_valuation))}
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
                          className={`cursor-pointer rounded-md px-2 py-1 font-medium transition-colors ${
                            selectedYear === 'ALL'
                              ? 'bg-card text-foreground shadow-sm'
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
                            className={`cursor-pointer rounded-md px-2 py-1 font-medium tabular transition-colors ${
                              selectedYear === yr
                                ? 'bg-card text-foreground shadow-sm'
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
                <TrendChart
                  data={chartData}
                  xKey="name"
                  height={264}
                  fmt={fmtUsd}
                  series={[
                    { key: 'Revenue', name: 'Revenue', color: 'var(--chart-1)' },
                    { key: 'Expenses', name: 'COGS & Expenses', color: 'var(--chart-4)' },
                    { key: 'Profit', name: 'Net Profit', color: 'var(--chart-2)' },
                  ]}
                />
              </Section>

              <Section title={`${t('arAging')} & ${t('apAging')}`} description={t('agingDesc')}>
                <div className="space-y-4 text-sm">
                  <Donut data={liquidityDonut} height={148} fmt={fmtUsd} />

                  <div className="grid grid-cols-2 gap-2.5 text-xs">
                    <div className="rounded-lg border bg-muted/40 px-3 py-2">
                      <div className="text-muted-foreground">{t('openAr')}</div>
                      <div className="mt-0.5 text-sm font-semibold text-primary tabular">
                        {fmtUsd(Number(data.ar_aging.total || 0))}
                      </div>
                    </div>
                    <div className="rounded-lg border bg-muted/40 px-3 py-2">
                      <div className="text-muted-foreground">{t('openAp')}</div>
                      <div className="mt-0.5 text-sm font-semibold text-warning tabular">
                        {fmtUsd(Number(data.ap_aging.total || 0))}
                      </div>
                    </div>
                  </div>

                  <div className="pt-1">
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
                        {data.low_stock_alerts.slice(0, 4).map((item) => (
                          <li
                            key={item.sku}
                            className="flex items-center justify-between rounded-lg border bg-danger-soft/40 px-3 py-2"
                          >
                            <span className="truncate font-medium">
                              {item.sku} — {item.name_en}
                            </span>
                            <Badge tone="danger" dot className="tabular">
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
