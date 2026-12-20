'use client';

import React, { useId } from 'react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip as ReTooltip,
  XAxis,
  YAxis,
} from 'recharts';

const TICK = { fontSize: 11, fill: 'var(--muted-foreground)' };

interface TipEntry {
  color?: string;
  name?: string;
  value?: number | string;
}

function ChartTip({
  active,
  payload,
  label,
  fmt,
}: {
  active?: boolean;
  payload?: TipEntry[];
  label?: string;
  fmt?: (v: number) => string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-lg border border-border bg-popover px-3 py-2 text-xs text-popover-foreground shadow-lg">
      {label != null && <p className="mb-1.5 font-semibold text-foreground">{label}</p>}
      <div className="space-y-1">
        {payload.map((p, i) => (
          <p key={i} className="flex items-center gap-3">
            <span className="size-2 shrink-0 rounded-full" style={{ background: p.color }} />
            <span className="text-muted-foreground">{p.name}</span>
            <span className="ml-auto font-mono font-semibold tabular">
              {fmt ? fmt(Number(p.value ?? 0)) : Number(p.value ?? 0).toLocaleString()}
            </span>
          </p>
        ))}
      </div>
    </div>
  );
}

export function TrendChart<T extends object>({
  data,
  xKey,
  series,
  height = 240,
  fmt,
}: {
  data: T[];
  xKey: keyof T & string;
  series: { key: keyof T & string; name: string; color: string }[];
  height?: number;
  fmt?: (v: number) => string;
}) {
  const uid = useId().replace(/:/g, '');
  if (!data?.length) {
    return (
      <div style={{ height }} className="grid place-items-center text-xs text-muted-foreground">
        No chart data available
      </div>
    );
  }
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2 text-xs">
        {series.map((s) => (
          <div
            key={s.key}
            className="inline-flex items-center gap-2 rounded-full border border-border bg-muted/40 px-2.5 py-1"
          >
            <span className="size-2 shrink-0 rounded-full" style={{ background: s.color }} />
            <span className="font-medium text-foreground khmer-safe">{s.name}</span>
          </div>
        ))}
      </div>
      <div style={{ height }} className="w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
            <defs>
              {series.map((s) => (
                <linearGradient key={s.key} id={`${uid}-${s.key}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={s.color} stopOpacity={0.32} />
                  <stop offset="95%" stopColor={s.color} stopOpacity={0.02} />
                </linearGradient>
              ))}
            </defs>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="var(--border)" />
            <XAxis dataKey={xKey} tick={TICK} axisLine={false} tickLine={false} />
            <YAxis
              tick={TICK}
              axisLine={false}
              tickLine={false}
              tickFormatter={(v) =>
                Math.abs(v) >= 1000 ? `${v < 0 ? '-' : ''}$${(Math.abs(v) / 1000).toFixed(0)}k` : String(v)
              }
            />
            <ReTooltip content={<ChartTip fmt={fmt} />} />
            {series.map((s) => (
              <Area
                key={s.key}
                type="monotone"
                dataKey={s.key}
                name={s.name}
                stroke={s.color}
                strokeWidth={2.25}
                fill={`url(#${uid}-${s.key})`}
                dot={false}
                activeDot={{ r: 4, strokeWidth: 2, stroke: 'var(--card)' }}
              />
            ))}
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}

export function Donut({
  data,
  height = 176,
  fmt,
  centre,
  sub,
}: {
  data: { name: string; value: number; color: string }[];
  height?: number;
  fmt?: (v: number) => string;
  centre?: string;
  sub?: string;
}) {
  const total = data.reduce((s, d) => s + d.value, 0);
  if (!total) {
    return (
      <div style={{ height }} className="grid place-items-center text-xs text-muted-foreground">
        No breakdown data yet
      </div>
    );
  }
  return (
    <div className="flex flex-col items-center gap-5 sm:flex-row">
      <div style={{ height, width: height }} className="relative shrink-0">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey="value"
              nameKey="name"
              innerRadius="62%"
              outerRadius="88%"
              paddingAngle={2.5}
              stroke="none"
            >
              {data.map((d, i) => (
                <Cell key={i} fill={d.color} />
              ))}
            </Pie>
            <ReTooltip content={<ChartTip fmt={fmt} />} />
          </PieChart>
        </ResponsiveContainer>
        {centre && (
          <div className="pointer-events-none absolute inset-0 grid place-items-center px-3 text-center">
            <div>
              <p className="text-sm font-bold tracking-tight text-foreground tabular">{centre}</p>
              {sub && <p className="text-[10.5px] font-medium text-muted-foreground khmer-safe">{sub}</p>}
            </div>
          </div>
        )}
      </div>
      <ul className="w-full space-y-2.5 text-xs">
        {data.map((d) => {
          const pct = Math.round((d.value / total) * 100);
          return (
            <li key={d.name} className="space-y-1">
              <div className="flex items-center gap-2">
                <span className="size-2.5 shrink-0 rounded-sm" style={{ background: d.color }} />
                <span className="truncate font-medium text-foreground khmer-safe">{d.name}</span>
                <span className="ml-auto font-mono font-semibold text-foreground tabular">
                  {fmt ? fmt(d.value) : d.value.toLocaleString()}
                </span>
                <span className="w-9 text-right font-mono text-[11px] text-muted-foreground tabular">{pct}%</span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
                <div className="h-full rounded-full transition-all" style={{ width: `${pct}%`, background: d.color }} />
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
