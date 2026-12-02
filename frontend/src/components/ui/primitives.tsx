'use client';

import * as React from 'react';
import { useTranslations } from 'next-intl';
import { cn, statusLabel } from '@/lib/utils';

export function Button({
  className,
  variant = 'default',
  size = 'default',
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'default' | 'destructive' | 'outline' | 'secondary' | 'ghost' | 'success';
  size?: 'default' | 'sm' | 'lg' | 'icon';
}) {
  const variants: Record<string, string> = {
    default: 'bg-primary text-primary-foreground shadow-sm hover:opacity-90',
    destructive: 'bg-destructive text-white shadow-sm hover:opacity-90',
    outline: 'border bg-card shadow-sm hover:bg-accent hover:text-accent-foreground',
    secondary: 'bg-secondary text-secondary-foreground hover:opacity-85',
    ghost: 'hover:bg-accent hover:text-accent-foreground',
    success: 'bg-success text-white shadow-sm hover:opacity-90',
  };
  const sizes: Record<string, string> = {
    default: 'h-9 px-4 py-2 text-sm',
    sm: 'h-8 rounded-md px-3 text-xs',
    lg: 'h-10 rounded-md px-6 text-sm',
    icon: 'h-9 w-9 p-0',
  };
  return (
    <button
      className={cn(
        'inline-flex cursor-pointer items-center justify-center gap-2 whitespace-nowrap rounded-md font-medium transition-colors disabled:pointer-events-none disabled:opacity-50',
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    />
  );
}

export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input
      ref={ref}
      className={cn(
        'flex h-9 w-full min-w-0 rounded-md border border-input bg-card px-3 py-1 text-sm shadow-sm transition-colors placeholder:text-muted-foreground focus-visible:border-ring focus-visible:outline-none disabled:opacity-50',
        className
      )}
      {...props}
    />
  )
);
Input.displayName = 'Input';

export function NativeSelect({ className, ...props }: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select
      className={cn(
        'flex h-9 w-full rounded-md border border-input bg-card px-2.5 text-sm shadow-sm focus-visible:border-ring focus-visible:outline-none disabled:opacity-50',
        className
      )}
      {...props}
    />
  );
}

export function Card({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn('rounded-xl border bg-card text-card-foreground shadow-[0_1px_2px_0_rgb(0_0_0/0.04)]', className)}
      {...props}
    />
  );
}

export function CardHeader({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn('flex flex-wrap items-start justify-between gap-3 px-5 pt-5', className)} {...props} />;
}

export function CardTitle({ className, ...props }: React.HTMLAttributes<HTMLHeadingElement>) {
  return <h3 className={cn('text-base font-semibold leading-tight', className)} {...props} />;
}

export function CardDescription({ className, ...props }: React.HTMLAttributes<HTMLParagraphElement>) {
  return <p className={cn('text-xs text-muted-foreground', className)} {...props} />;
}

export function CardContent({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn('px-5 py-4', className)} {...props} />;
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('animate-pulse rounded-md bg-muted', className)} />;
}

const BADGE_TONES: Record<string, string> = {
  default: 'bg-secondary text-secondary-foreground border-border',
  success: 'bg-success-soft text-success border-success/20',
  warning: 'bg-warning-soft text-warning border-warning/25',
  danger: 'bg-danger-soft text-danger border-danger/20',
  info: 'bg-info-soft text-info border-info/20',
  outline: 'bg-transparent text-foreground border-border',
  primary: 'bg-accent text-accent-foreground border-primary/20',
  gold: 'bg-gold/15 text-gold-foreground border-gold/30',
};

export function Badge({
  tone = 'default',
  className,
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & { tone?: keyof typeof BADGE_TONES }) {
  return (
    <span
      className={cn(
        'inline-flex h-5 items-center gap-1 whitespace-nowrap rounded-full border px-2 text-[11px] font-medium',
        BADGE_TONES[tone],
        className
      )}
      {...props}
    />
  );
}

const STATUS_TONE: Record<string, keyof typeof BADGE_TONES> = {
  ACTIVE: 'success',
  APPROVED: 'info',
  CONFIRMED: 'success',
  COMPLETED: 'success',
  POSTED: 'success',
  PAID: 'success',
  MATCHED: 'success',
  OPEN: 'success',
  RECEIVED: 'success',
  DRAFT: 'default',
  PENDING_APPROVAL: 'warning',
  IN_TRANSIT: 'info',
  PARTIALLY_PAID: 'warning',
  PARTIALLY_DELIVERED: 'warning',
  PARTIALLY_RECEIVED: 'warning',
  SOFT_CLOSED: 'warning',
  VARIANCE_HOLD: 'warning',
  CREDIT_HOLD: 'danger',
  REJECTED: 'danger',
  REVERSED: 'danger',
  CANCELLED: 'outline',
  LOCKED: 'danger',
  BLOCKED: 'danger',
  OVERRIDDEN: 'gold',
};

export function StatusBadge({ status, className }: { status?: string | null; className?: string }) {
  const tStatuses = useTranslations('statuses');
  if (!status) return <span className="text-muted-foreground">—</span>;
  const label = tStatuses.has(status) ? tStatuses(status) : statusLabel(status);
  return (
    <Badge tone={STATUS_TONE[status] ?? 'default'} className={className}>
      {label}
    </Badge>
  );
}

export function Alert({
  tone = 'info',
  title,
  children,
  className,
}: {
  tone?: 'info' | 'warning' | 'danger' | 'success';
  title?: string;
  children?: React.ReactNode;
  className?: string;
}) {
  const tones = {
    info: 'border-info/20 bg-info-soft/60 text-info',
    warning: 'border-warning/25 bg-warning-soft/70 text-warning',
    danger: 'border-danger/20 bg-danger-soft/70 text-danger',
    success: 'border-success/20 bg-success-soft/70 text-success',
  };
  return (
    <div
      role={tone === 'danger' ? 'alert' : 'status'}
      className={cn('rounded-lg border px-4 py-3 text-sm', tones[tone], className)}
    >
      {title && <p className="font-semibold">{title}</p>}
      {children && <div className={cn(title && 'mt-1', 'text-foreground/85')}>{children}</div>}
    </div>
  );
}

export function PageHeader({
  title,
  description,
  icon: Icon,
  actions,
}: {
  title: string;
  description?: string;
  icon?: React.ComponentType<{ className?: string }>;
  actions?: React.ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="flex items-center gap-3 min-w-0">
        {Icon && (
          <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-accent text-primary">
            <Icon className="size-5" />
          </span>
        )}
        <div className="min-w-0">
          <h1 className="truncate text-2xl font-semibold tracking-tight">{title}</h1>
          {description && <p className="mt-0.5 max-w-3xl text-sm text-muted-foreground">{description}</p>}
        </div>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function StatCard({
  label,
  value,
  hint,
  icon: Icon,
  tone = 'default',
  className,
}: {
  label: string;
  value: React.ReactNode;
  hint?: string;
  icon?: React.ComponentType<{ className?: string }>;
  tone?: 'default' | 'success' | 'warning' | 'danger' | 'info' | 'gold';
  className?: string;
}) {
  const ring = {
    default: 'bg-accent text-primary',
    success: 'bg-success-soft text-success',
    warning: 'bg-warning-soft text-warning',
    danger: 'bg-danger-soft text-danger',
    info: 'bg-info-soft text-info',
    gold: 'bg-gold/15 text-gold-foreground',
  }[tone];
  return (
    <Card className={cn('relative h-full overflow-hidden bg-gradient-to-b from-card to-muted/30 p-4 transition-all hover:border-primary/30', className)}>
      <div className="flex items-start justify-between gap-3">
        <p className="text-[13px] font-medium text-muted-foreground">{label}</p>
        {Icon && (
          <span className={cn('grid size-8 shrink-0 place-items-center rounded-lg', ring)}>
            <Icon className="size-4" />
          </span>
        )}
      </div>
      <div className="mt-2 text-2xl font-semibold tracking-tight tabular">{value}</div>
      {hint && <p className="mt-1.5 line-clamp-2 text-xs text-muted-foreground">{hint}</p>}
    </Card>
  );
}

export function Section({
  title,
  description,
  actions,
  children,
  className,
}: {
  title: string;
  description?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <Card className={cn('flex flex-col', className)}>
      <CardHeader className="pb-2">
        <div>
          <CardTitle>{title}</CardTitle>
          {description && <CardDescription className="mt-0.5">{description}</CardDescription>}
        </div>
        {actions}
      </CardHeader>
      <CardContent className="flex-1">{children}</CardContent>
    </Card>
  );
}
