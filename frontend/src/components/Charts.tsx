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
      {label != null && <div className="mb-1 font-medium text-muted-foreground">{label}</div>}
      {payload.map((p, i) => (
        <div key={i} className="flex items-center justify-between gap-4">
          <span className="flex items-center gap-1.5 text-muted-foreground">
            <span className="size-2 rounded-full" style={{ background: p.color }} />
            {p.name}
          </span>
          <span className="font-semibold tabular">
            {fmt ? fmt(Number(p.value ?? 0)) : Number(p.value ?? 0).toLocaleString()}
          </span>
        </div>
      ))}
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
    <div style={{ height }}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
          <defs>
            {series.map((s) => (
              <linearGradient key={s.key} id={`${uid}-${s.key}`} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={s.color} stopOpacity={0.28} />
                <stop offset="100%" stopColor={s.color} stopOpacity={0} />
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
              strokeWidth={2}
              fill={`url(#${uid}-${s.key})`}
              dot={false}
              activeDot={{ r: 4, strokeWidth: 0 }}
            />
          ))}
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export function Donut({
  data,
  height = 176,
  fmt,
}: {
  data: { name: string; value: number; color: string }[];
  height?: number;
  fmt?: (v: number) => string;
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
    <div className="flex flex-col items-center gap-4 sm:flex-row">
      <div style={{ height, width: height }} className="shrink-0">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={data}
              dataKey="value"
              nameKey="name"
              innerRadius="62%"
              outerRadius="88%"
              paddingAngle={2}
              stroke="none"
            >
              {data.map((d, i) => (
                <Cell key={i} fill={d.color} />
              ))}
            </Pie>
            <ReTooltip content={<ChartTip fmt={fmt} />} />
          </PieChart>
        </ResponsiveContainer>
      </div>
      <ul className="w-full space-y-2 text-xs">
        {data.map((d) => {
          const pct = Math.round((d.value / total) * 100);
          return (
            <li key={d.name}>
              <div className="flex items-center justify-between gap-2">
                <span className="flex min-w-0 items-center gap-2 truncate text-muted-foreground">
                  <span className="size-2.5 shrink-0 rounded-sm" style={{ background: d.color }} />
                  <span className="truncate">{d.name}</span>
                </span>
                <span className="font-semibold tabular text-foreground">
                  {fmt ? fmt(d.value) : d.value.toLocaleString()}{' '}
                  <span className="font-normal text-muted-foreground">({pct}%)</span>
                </span>
              </div>
              <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-muted">
                <div className="h-full rounded-full" style={{ width: `${pct}%`, background: d.color }} />
              </div>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
