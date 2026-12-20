'use client';

import * as React from 'react';
import { createPortal } from 'react-dom';
import { Check, ChevronDown, Search, X } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { cn, statusLabel } from '@/lib/utils';

/* ─────────────────────────── PORTAL AUTO-FLIPPING TOOLTIP ─────────────────────────── */
export function Tooltip({
  content,
  side = 'top',
  children,
  className,
}: {
  content?: React.ReactNode;
  side?: 'top' | 'bottom' | 'left' | 'right';
  children: React.ReactElement;
  className?: string;
}) {
  const [open, setOpen] = React.useState(false);
  const [mounted, setMounted] = React.useState(false);
  const [coords, setCoords] = React.useState<{ top: number; left: number; actualSide: 'top' | 'bottom' | 'left' | 'right' }>({
    top: 0,
    left: 0,
    actualSide: side,
  });
  const triggerRef = React.useRef<HTMLElement | null>(null);
  const id = React.useId();

  React.useEffect(() => {
    setMounted(true);
  }, []);

  const updatePosition = React.useCallback(() => {
    const el = triggerRef.current;
    if (!el || typeof window === 'undefined') return;
    const rect = el.getBoundingClientRect();
    const pad = 8;
    let actualSide = side;
    if (side === 'top' && rect.top < 44) actualSide = 'bottom';
    if (side === 'bottom' && window.innerHeight - rect.bottom < 44) actualSide = 'top';
    if (side === 'left' && rect.left < 140) actualSide = 'right';
    if (side === 'right' && window.innerWidth - rect.right < 140) actualSide = 'left';

    let top = rect.top - pad;
    let left = rect.left + rect.width / 2;
    if (actualSide === 'bottom') {
      top = rect.bottom + pad;
      left = rect.left + rect.width / 2;
    } else if (actualSide === 'left') {
      top = rect.top + rect.height / 2;
      left = rect.left - pad;
    } else if (actualSide === 'right') {
      top = rect.top + rect.height / 2;
      left = rect.right + pad;
    }
    const clampedLeft =
      actualSide === 'top' || actualSide === 'bottom'
        ? Math.min(Math.max(left, 16), window.innerWidth - 16)
        : left;
    setCoords({ top, left: clampedLeft, actualSide });
  }, [side]);

  React.useEffect(() => {
    if (!open) return;
    updatePosition();
    window.addEventListener('scroll', updatePosition, true);
    window.addEventListener('resize', updatePosition);
    return () => {
      window.removeEventListener('scroll', updatePosition, true);
      window.removeEventListener('resize', updatePosition);
    };
  }, [open, updatePosition]);

  if (!content) return children;

  const transformClass =
    coords.actualSide === 'top'
      ? '-translate-x-1/2 -translate-y-full'
      : coords.actualSide === 'bottom'
      ? '-translate-x-1/2'
      : coords.actualSide === 'left'
      ? '-translate-x-full -translate-y-1/2'
      : '-translate-y-1/2';

  const childProps = children.props as Record<string, unknown>;

  return (
    <>
      {React.cloneElement(children as React.ReactElement<Record<string, unknown>>, {
        ref: (node: HTMLElement | null) => {
          triggerRef.current = node;
          const childRef = (children as unknown as { ref?: React.Ref<HTMLElement> }).ref;
          if (typeof childRef === 'function') childRef(node);
          else if (childRef && typeof childRef === 'object') {
            (childRef as React.MutableRefObject<HTMLElement | null>).current = node;
          }
        },
        'aria-describedby': open ? id : undefined,
        onMouseEnter: (e: React.MouseEvent) => {
          updatePosition();
          setOpen(true);
          if (typeof childProps.onMouseEnter === 'function') (childProps.onMouseEnter as (ev: React.MouseEvent) => void)(e);
        },
        onMouseLeave: (e: React.MouseEvent) => {
          setOpen(false);
          if (typeof childProps.onMouseLeave === 'function') (childProps.onMouseLeave as (ev: React.MouseEvent) => void)(e);
        },
        onFocus: (e: React.FocusEvent) => {
          updatePosition();
          setOpen(true);
          if (typeof childProps.onFocus === 'function') (childProps.onFocus as (ev: React.FocusEvent) => void)(e);
        },
        onBlur: (e: React.FocusEvent) => {
          setOpen(false);
          if (typeof childProps.onBlur === 'function') (childProps.onBlur as (ev: React.FocusEvent) => void)(e);
        },
      })}
      {mounted &&
        open &&
        createPortal(
          <div
            id={id}
            role="tooltip"
            style={{ top: coords.top, left: coords.left }}
            className={cn(
              'pointer-events-none fixed z-[120] max-w-xs rounded-lg border border-white/10 bg-slate-900 px-2.5 py-1.5 text-[11px] font-medium leading-snug text-white shadow-lg dark:border-border dark:bg-popover dark:text-popover-foreground khmer-safe',
              transformClass,
              className
            )}
          >
            {content}
          </div>,
          document.body
        )}
    </>
  );
}

/* ─────────────────────────── BUTTON ─────────────────────────── */
export function Button({
  className,
  variant = 'default',
  size = 'default',
  tooltip,
  disabled,
  children,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'default' | 'primary' | 'destructive' | 'danger' | 'outline' | 'secondary' | 'ghost' | 'success';
  size?: 'default' | 'md' | 'sm' | 'xs' | 'lg' | 'icon' | 'iconSm';
  tooltip?: string;
}) {
  const variants: Record<string, string> = {
    default: 'border border-primary bg-primary text-primary-foreground shadow-sm hover:bg-primary/90',
    primary: 'border border-primary bg-primary text-primary-foreground shadow-sm hover:bg-primary/90',
    destructive: 'border border-destructive bg-destructive text-white shadow-sm hover:bg-destructive/90',
    danger: 'border border-destructive bg-destructive text-white shadow-sm hover:bg-destructive/90',
    outline: 'border border-input bg-background text-foreground shadow-sm hover:bg-accent hover:text-accent-foreground hover:border-primary/40',
    secondary: 'border border-border bg-secondary text-secondary-foreground shadow-sm hover:bg-accent hover:text-accent-foreground hover:border-primary/30',
    ghost: 'text-muted-foreground hover:bg-accent hover:text-accent-foreground',
    success: 'border border-success bg-success text-white shadow-sm hover:opacity-90',
  };
  const sizes: Record<string, string> = {
    default: 'h-9 px-4 py-2 text-sm rounded-lg',
    md: 'h-9 px-3.5 text-xs rounded-lg',
    sm: 'h-8 rounded-lg px-3 text-xs',
    xs: 'h-7 rounded-md px-2.5 text-xs',
    lg: 'min-h-[48px] rounded-lg px-5 text-sm',
    icon: 'h-9 w-9 p-0 rounded-lg',
    iconSm: 'h-7 w-7 p-0 rounded-md',
  };

  const btn = (
    <button
      disabled={disabled}
      aria-label={props['aria-label'] || (typeof children !== 'string' ? tooltip : undefined)}
      className={cn(
        'inline-flex cursor-pointer items-center justify-center gap-2 whitespace-nowrap font-medium transition-all active:scale-[0.98] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/40 disabled:pointer-events-none disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0',
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    >
      {children}
    </button>
  );

  if (!tooltip) return btn;
  if (disabled) {
    return (
      <Tooltip content={tooltip}>
        <span className="inline-flex">{btn}</span>
      </Tooltip>
    );
  }
  return <Tooltip content={tooltip}>{btn}</Tooltip>;
}

/* ─────────────────────────── INPUT & SELECTS ─────────────────────────── */
export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className, ...props }, ref) => (
    <input
      ref={ref}
      data-slot="input"
      className={cn(
        'flex h-9 w-full min-w-0 rounded-lg border border-input bg-card px-3 py-1.5 text-sm text-foreground shadow-sm transition-colors placeholder:text-muted-foreground focus-visible:border-ring focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/25 disabled:opacity-50',
        className
      )}
      {...props}
    />
  )
);
Input.displayName = 'Input';

function nodeToText(node: React.ReactNode): string {
  if (node == null || typeof node === 'boolean') return '';
  if (typeof node === 'string' || typeof node === 'number') return String(node);
  if (Array.isArray(node)) return node.map(nodeToText).join('');
  if (React.isValidElement(node)) {
    return nodeToText((node.props as { children?: React.ReactNode }).children);
  }
  return '';
}

function extractSelectOptions(children: React.ReactNode): SelectOption[] {
  const out: SelectOption[] = [];
  const walk = (nodes: React.ReactNode) => {
    React.Children.forEach(nodes, (child) => {
      if (!React.isValidElement(child)) return;
      const cProps = child.props as {
        value?: string | number;
        children?: React.ReactNode;
      };
      if (child.type === 'option') {
        const label = nodeToText(cProps.children).trim();
        const val = cProps.value !== undefined ? String(cProps.value) : label;
        out.push({ value: val, label: label || val });
      } else if (cProps.children) {
        walk(cProps.children);
      }
    });
  };
  walk(children);
  return out;
}

export function NativeSelect({
  className,
  children,
  value,
  defaultValue,
  onChange,
  disabled,
  id,
  name,
  'aria-label': ariaLabel,
}: React.SelectHTMLAttributes<HTMLSelectElement>) {
  const options = React.useMemo(() => extractSelectOptions(children), [children]);
  const [internalVal, setInternalVal] = React.useState<string>(() =>
    defaultValue !== undefined ? String(defaultValue) : ''
  );

  const isControlled = value !== undefined;
  const rawVal = isControlled ? String(value) : internalVal;
  const effectiveVal =
    rawVal !== '' || options.some((o) => o.value === '')
      ? rawVal
      : options[0]?.value ?? '';

  const handleSelect = (nextVal: string) => {
    if (!isControlled) setInternalVal(nextVal);
    if (onChange) {
      const syntheticEvent = {
        target: { value: nextVal, name: name ?? '' },
        currentTarget: { value: nextVal, name: name ?? '' },
        preventDefault: () => {},
        stopPropagation: () => {},
      } as unknown as React.ChangeEvent<HTMLSelectElement>;
      onChange(syntheticEvent);
    }
  };

  return (
    <div className="relative w-full">
      {name && <input type="hidden" name={name} value={effectiveVal} />}
      <Select
        id={id}
        ariaLabel={ariaLabel}
        value={effectiveVal}
        onChange={handleSelect}
        options={options}
        disabled={disabled || options.length === 0}
        placeholder={options.length === 0 ? 'No options' : 'Select...'}
        className={className}
      />
    </div>
  );
}

export interface SelectOption {
  value: string;
  label: string;
  hint?: string;
}

export function Select({
  value,
  onChange,
  options,
  placeholder = 'Select...',
  searchable,
  disabled,
  className,
  id,
  ariaLabel,
}: {
  value: string;
  onChange: (val: string) => void;
  options: SelectOption[];
  placeholder?: string;
  searchable?: boolean;
  disabled?: boolean;
  className?: string;
  id?: string;
  ariaLabel?: string;
}) {
  const [open, setOpen] = React.useState(false);
  const [mounted, setMounted] = React.useState(false);
  const [query, setQuery] = React.useState('');
  const [pos, setPos] = React.useState<{ top?: number; bottom?: number; left: number; width: number }>({
    top: 0,
    left: 0,
    width: 220,
  });
  const btnRef = React.useRef<HTMLButtonElement | null>(null);
  const popRef = React.useRef<HTMLDivElement | null>(null);
  const searchRef = React.useRef<HTMLInputElement | null>(null);

  React.useEffect(() => {
    setMounted(true);
  }, []);

  const showSearch = searchable ?? options.length >= 8;
  const selected = options.find((o) => o.value === value);
  const filtered = React.useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return options;
    return options.filter(
      (o) =>
        o.label.toLowerCase().includes(q) ||
        o.value.toLowerCase().includes(q) ||
        (o.hint && o.hint.toLowerCase().includes(q))
    );
  }, [options, query]);

  const updatePos = React.useCallback(() => {
    const el = btnRef.current;
    if (!el || typeof window === 'undefined') return;
    const rect = el.getBoundingClientRect();
    const spaceBelow = window.innerHeight - rect.bottom;
    const estHeight = Math.min(options.length * 38 + (showSearch ? 48 : 16), 296);
    const openUp = spaceBelow < estHeight && rect.top > spaceBelow;
    const width = Math.max(rect.width, 190);
    const left = Math.min(rect.left, Math.max(8, window.innerWidth - width - 8));
    if (openUp) {
      setPos({ bottom: window.innerHeight - rect.top + 6, left, width });
    } else {
      setPos({ top: rect.bottom + 6, left, width });
    }
  }, [options.length, showSearch]);

  React.useEffect(() => {
    if (!open) return;
    updatePos();
    if (showSearch) {
      requestAnimationFrame(() => searchRef.current?.focus());
    }
    const onDown = (e: MouseEvent) => {
      const t = e.target as Node;
      if (btnRef.current?.contains(t) || popRef.current?.contains(t)) return;
      setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    window.addEventListener('mousedown', onDown);
    window.addEventListener('keydown', onKey);
    window.addEventListener('scroll', updatePos, true);
    window.addEventListener('resize', updatePos);
    return () => {
      window.removeEventListener('mousedown', onDown);
      window.removeEventListener('keydown', onKey);
      window.removeEventListener('scroll', updatePos, true);
      window.removeEventListener('resize', updatePos);
    };
  }, [open, showSearch, updatePos]);

  return (
    <>
      <button
        ref={btnRef}
        id={id}
        type="button"
        disabled={disabled}
        aria-label={ariaLabel}
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => {
          if (disabled) return;
          setQuery('');
          setOpen((v) => !v);
        }}
        className={cn(
          'inline-flex h-9 w-full cursor-pointer items-center justify-between gap-2 rounded-lg border border-border bg-card px-3 text-left text-xs font-medium text-foreground shadow-[0_1px_2px_0_rgb(0_0_0/0.04)] transition-colors hover:border-primary/40 focus-visible:border-ring focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/20 disabled:cursor-not-allowed disabled:opacity-50',
          open && 'border-primary/50 ring-2 ring-ring/20',
          className
        )}
      >
        <span className={cn('truncate', !selected && 'text-muted-foreground')}>
          {selected ? selected.label : placeholder}
        </span>
        <ChevronDown
          className={cn(
            'size-3.5 shrink-0 text-muted-foreground transition-transform duration-150',
            open && 'rotate-180 text-primary'
          )}
        />
      </button>

      {mounted &&
        open &&
        createPortal(
          <div
            ref={popRef}
            role="listbox"
            style={{
              top: pos.top,
              bottom: pos.bottom,
              left: pos.left,
              width: pos.width,
            }}
            className="fixed z-[115] overflow-hidden rounded-xl border border-border bg-popover p-1.5 text-popover-foreground shadow-xl"
          >
            {showSearch && (
              <div className="mb-1 flex items-center gap-2 rounded-lg border border-border bg-background/70 px-2.5 py-1.5">
                <Search className="size-3.5 shrink-0 text-muted-foreground" />
                <input
                  ref={searchRef}
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search options..."
                  className="w-full bg-transparent text-xs text-foreground placeholder:text-muted-foreground focus:outline-none"
                />
              </div>
            )}
            <div className="max-h-60 space-y-0.5 overflow-y-auto scrollbar-thin">
              {filtered.length === 0 ? (
                <div className="px-3 py-4 text-center text-xs text-muted-foreground">No matching options</div>
              ) : (
                filtered.map((opt) => {
                  const active = opt.value === value;
                  return (
                    <button
                      key={opt.value}
                      type="button"
                      role="option"
                      aria-selected={active}
                      onClick={() => {
                        onChange(opt.value);
                        setOpen(false);
                      }}
                      className={cn(
                        'flex w-full cursor-pointer items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-left text-xs transition-colors',
                        active
                          ? 'bg-accent font-semibold text-primary'
                          : 'text-popover-foreground hover:bg-muted/70'
                      )}
                    >
                      <span className="min-w-0 flex-1 truncate">
                        {opt.label}
                        {opt.hint && <span className="ml-1.5 text-[11px] text-muted-foreground">{opt.hint}</span>}
                      </span>
                      {active && <Check className="size-3.5 shrink-0 text-primary" />}
                    </button>
                  );
                })
              )}
            </div>
          </div>,
          document.body
        )}
    </>
  );
}

export interface DropdownMenuItem {
  key: string;
  label: string;
  sub?: string;
  icon?: React.ComponentType<{ className?: string }>;
  onSelect: () => void;
  danger?: boolean;
}

export function DropdownButton({
  label,
  icon: Icon,
  items,
  variant = 'outline',
  size = 'sm',
  align = 'end',
  className,
}: {
  label: React.ReactNode;
  icon?: React.ComponentType<{ className?: string }>;
  items: DropdownMenuItem[];
  variant?: 'default' | 'primary' | 'outline' | 'secondary' | 'ghost';
  size?: 'default' | 'sm' | 'xs';
  align?: 'start' | 'end';
  className?: string;
}) {
  const [open, setOpen] = React.useState(false);
  const [mounted, setMounted] = React.useState(false);
  const [pos, setPos] = React.useState<{ top?: number; bottom?: number; left: number; width: number }>({
    top: 0,
    left: 0,
    width: 210,
  });
  const btnRef = React.useRef<HTMLButtonElement | null>(null);
  const popRef = React.useRef<HTMLDivElement | null>(null);

  React.useEffect(() => {
    setMounted(true);
  }, []);

  const updatePos = React.useCallback(() => {
    const el = btnRef.current;
    if (!el || typeof window === 'undefined') return;
    const rect = el.getBoundingClientRect();
    const menuWidth = Math.max(rect.width, 200);
    const estHeight = Math.min(items.length * 40 + 16, 280);
    const spaceBelow = window.innerHeight - rect.bottom;
    const openUp = spaceBelow < estHeight && rect.top > spaceBelow;
    const rawLeft = align === 'end' ? rect.right - menuWidth : rect.left;
    const left = Math.min(Math.max(8, rawLeft), Math.max(8, window.innerWidth - menuWidth - 8));
    if (openUp) {
      setPos({ bottom: window.innerHeight - rect.top + 6, left, width: menuWidth });
    } else {
      setPos({ top: rect.bottom + 6, left, width: menuWidth });
    }
  }, [align, items.length]);

  React.useEffect(() => {
    if (!open) return;
    updatePos();
    const onDown = (e: MouseEvent) => {
      const t = e.target as Node;
      if (btnRef.current?.contains(t) || popRef.current?.contains(t)) return;
      setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false);
    };
    window.addEventListener('mousedown', onDown);
    window.addEventListener('keydown', onKey);
    window.addEventListener('scroll', updatePos, true);
    window.addEventListener('resize', updatePos);
    return () => {
      window.removeEventListener('mousedown', onDown);
      window.removeEventListener('keydown', onKey);
      window.removeEventListener('scroll', updatePos, true);
      window.removeEventListener('resize', updatePos);
    };
  }, [open, updatePos]);

  const variants: Record<string, string> = {
    default: 'bg-primary text-primary-foreground shadow-sm hover:opacity-92',
    primary: 'bg-primary text-primary-foreground shadow-sm hover:opacity-92',
    outline: 'border border-border bg-card text-foreground shadow-[0_1px_2px_0_rgb(0_0_0/0.04)] hover:border-primary/40 hover:bg-accent/50',
    secondary: 'bg-secondary text-secondary-foreground hover:opacity-88',
    ghost: 'text-muted-foreground hover:bg-accent hover:text-accent-foreground',
  };
  const sizes: Record<string, string> = {
    default: 'h-9 px-3.5 text-xs rounded-lg',
    sm: 'h-8 px-3 text-xs rounded-lg',
    xs: 'h-7 px-2.5 text-xs rounded-md',
  };

  return (
    <>
      <button
        ref={btnRef}
        type="button"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className={cn(
          'inline-flex cursor-pointer items-center justify-center gap-1.5 whitespace-nowrap font-medium transition-all focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring/30',
          variants[variant],
          sizes[size],
          className
        )}
      >
        {Icon && <Icon className="size-3.5 shrink-0" />}
        <span>{label}</span>
        <ChevronDown className={cn('size-3.5 shrink-0 opacity-75 transition-transform duration-150', open && 'rotate-180')} />
      </button>

      {mounted &&
        open &&
        createPortal(
          <div
            ref={popRef}
            role="menu"
            style={{ top: pos.top, bottom: pos.bottom, left: pos.left, width: pos.width }}
            className="fixed z-[115] space-y-0.5 overflow-hidden rounded-xl border border-border bg-popover p-1.5 text-popover-foreground shadow-xl"
          >
            {items.map((item) => {
              const ItemIcon = item.icon;
              return (
                <button
                  key={item.key}
                  type="button"
                  role="menuitem"
                  onClick={() => {
                    setOpen(false);
                    item.onSelect();
                  }}
                  className={cn(
                    'flex w-full cursor-pointer items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-xs transition-colors',
                    item.danger ? 'text-danger hover:bg-danger-soft/50' : 'text-foreground hover:bg-accent'
                  )}
                >
                  {ItemIcon && (
                    <span className={cn('grid size-6 shrink-0 place-items-center rounded-md', item.danger ? 'bg-danger-soft text-danger' : 'bg-accent text-primary')}>
                      <ItemIcon className="size-3.5" />
                    </span>
                  )}
                  <span className="min-w-0 flex-1">
                    <span className="block truncate font-medium">{item.label}</span>
                    {item.sub && <span className="block truncate font-mono text-[10px] text-muted-foreground">{item.sub}</span>}
                  </span>
                </button>
              );
            })}
          </div>,
          document.body
        )}
    </>
  );
}

/* ─────────────────────────── CARDS & MODAL ─────────────────────────── */
export function Card({
  className,
  interactive = false,
  ...props
}: React.HTMLAttributes<HTMLDivElement> & { interactive?: boolean }) {
  return (
    <div
      data-slot="card"
      className={cn(
        'rounded-xl border border-border bg-card text-card-foreground shadow-[0_1px_2px_0_rgb(0_0_0/0.04)]',
        interactive && 'transition-all hover:-translate-y-px hover:border-primary/30 hover:shadow-md',
        className
      )}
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

export function Modal({
  open,
  onClose,
  title,
  description,
  children,
  footer,
  size = 'md',
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children: React.ReactNode;
  footer?: React.ReactNode;
  size?: 'sm' | 'md' | 'lg' | 'xl';
}) {
  React.useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;
  const maxW = { sm: 'max-w-md', md: 'max-w-xl', lg: 'max-w-3xl', xl: 'max-w-5xl' }[size];

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4 backdrop-blur-sm"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className={cn(
          'flex max-h-[90vh] w-full flex-col overflow-hidden rounded-xl border border-border bg-card text-card-foreground shadow-xl',
          maxW
        )}
      >
        <div className="flex items-start justify-between gap-4 border-b border-border bg-muted/50 px-6 py-4">
          <div className="min-w-0">
            <h3 className="text-lg font-semibold text-card-foreground khmer-safe">{title}</h3>
            {description && <p className="mt-0.5 text-xs text-muted-foreground khmer-safe">{description}</p>}
          </div>
          <Tooltip content="Close (Esc)" side="left">
            <button
              type="button"
              onClick={onClose}
              aria-label="Close dialog"
              className="grid size-8 shrink-0 cursor-pointer place-items-center rounded-lg border border-border bg-card text-muted-foreground shadow-sm transition-colors hover:bg-accent hover:text-foreground"
            >
              <X className="size-4" />
            </button>
          </Tooltip>
        </div>
        <div className="flex-1 overflow-y-auto p-6 scrollbar-thin">{children}</div>
        {footer && (
          <div className="flex items-center justify-end gap-2 border-t border-border bg-muted/40 px-6 py-3.5">
            {footer}
          </div>
        )}
      </div>
    </div>
  );
}

/* ─────────────────────────── BADGES & STATUS ─────────────────────────── */
const BADGE_TONES: Record<string, string> = {
  default: 'bg-secondary text-secondary-foreground border-border',
  slate: 'bg-secondary text-secondary-foreground border-border',
  success: 'bg-success-soft text-success border-success/20',
  emerald: 'bg-success-soft text-success border-success/20',
  teal: 'bg-success-soft text-success border-success/20',
  warning: 'bg-warning-soft text-warning border-warning/25',
  amber: 'bg-warning-soft text-warning border-warning/25',
  danger: 'bg-danger-soft text-danger border-danger/20',
  rose: 'bg-danger-soft text-danger border-danger/20',
  info: 'bg-info-soft text-info border-info/20',
  blue: 'bg-info-soft text-info border-info/20',
  outline: 'bg-transparent text-foreground border-border',
  primary: 'bg-accent text-accent-foreground border-primary/20',
  indigo: 'bg-accent text-accent-foreground border-primary/20',
  purple: 'bg-accent text-accent-foreground border-primary/20',
  gold: 'bg-gold/15 text-gold-foreground border-gold/30',
};

const BADGE_DOTS: Record<string, string> = {
  default: 'bg-muted-foreground',
  slate: 'bg-muted-foreground',
  success: 'bg-success',
  emerald: 'bg-success',
  teal: 'bg-success',
  warning: 'bg-warning',
  amber: 'bg-warning',
  danger: 'bg-danger',
  rose: 'bg-danger',
  info: 'bg-info',
  blue: 'bg-info',
  outline: 'bg-foreground',
  primary: 'bg-primary',
  indigo: 'bg-primary',
  purple: 'bg-primary',
  gold: 'bg-gold',
};

export function Badge({
  tone = 'default',
  dot,
  className,
  children,
  ...props
}: React.HTMLAttributes<HTMLSpanElement> & {
  tone?: keyof typeof BADGE_TONES;
  dot?: boolean;
}) {
  return (
    <span
      className={cn(
        'inline-flex h-5 items-center gap-1.5 whitespace-nowrap rounded-full border px-2 text-[11px] font-medium',
        BADGE_TONES[tone] ?? BADGE_TONES.default,
        className
      )}
      {...props}
    >
      {dot && <span className={cn('size-1.5 shrink-0 rounded-full', BADGE_DOTS[tone] ?? BADGE_DOTS.default)} />}
      {children}
    </span>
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
    <Badge tone={STATUS_TONE[status] ?? 'default'} dot className={className}>
      {label}
    </Badge>
  );
}

/* ─────────────────────────── ALERTS & HEADERS & SECTIONS ─────────────────────────── */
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
      <div className="flex min-w-0 items-center gap-3">
        {Icon && (
          <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-accent text-primary">
            <Icon className="size-5" />
          </span>
        )}
        <div className="min-w-0">
          <h1 className="truncate text-2xl font-semibold tracking-tight text-foreground khmer-safe">{title}</h1>
          {description && <p className="mt-1 max-w-3xl text-sm text-muted-foreground khmer-safe">{description}</p>}
        </div>
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function StatCard({
  label,
  value,
  subvalue,
  hint,
  footer,
  icon: Icon,
  tone = 'default',
  trend,
  className,
}: {
  label: string;
  value: React.ReactNode;
  subvalue?: React.ReactNode;
  hint?: string;
  footer?: React.ReactNode;
  icon?: React.ComponentType<{ className?: string }>;
  tone?: 'default' | 'success' | 'warning' | 'danger' | 'info' | 'gold';
  trend?: { value: string; up?: boolean };
  className?: string;
}) {
  const badgeTone = {
    default: 'bg-accent text-primary',
    success: 'bg-success-soft text-success',
    warning: 'bg-warning-soft text-warning',
    danger: 'bg-danger-soft text-danger',
    info: 'bg-info-soft text-info',
    gold: 'bg-gold/15 text-gold-foreground',
  }[tone];
  return (
    <Card
      interactive
      className={cn(
        'relative h-full overflow-hidden bg-gradient-to-b from-card to-muted/30 p-4',
        className
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <p className="text-[13px] font-medium text-muted-foreground khmer-safe">{label}</p>
        {Icon && (
          <span className={cn('grid size-8 shrink-0 place-items-center rounded-lg', badgeTone)}>
            <Icon className="size-4" />
          </span>
        )}
      </div>
      <div className="mt-2 flex items-baseline gap-2">
        <div className="text-[1.65rem] leading-tight font-semibold tracking-tight text-foreground tabular">{value}</div>
        {trend && (
          <span
            className={cn(
              'rounded-full px-2 py-0.5 text-[11px] font-semibold',
              trend.up !== false ? 'bg-success-soft text-success' : 'bg-danger-soft text-danger'
            )}
          >
            {trend.value}
          </span>
        )}
      </div>
      {subvalue && <p className="mt-0.5 text-xs font-medium text-muted-foreground tabular khmer-safe">{subvalue}</p>}
      {hint && !subvalue && <p className="mt-1 line-clamp-2 text-xs text-muted-foreground khmer-safe">{hint}</p>}
      {footer && <div className="mt-2.5 border-t border-border/60 pt-2 text-xs text-muted-foreground">{footer}</div>}
    </Card>
  );
}

export function Section({
  title,
  description,
  actions,
  children,
  flush,
  className,
}: {
  title: string;
  description?: string;
  actions?: React.ReactNode;
  children: React.ReactNode;
  flush?: boolean;
  className?: string;
}) {
  return (
    <Card className={cn('flex flex-col overflow-hidden', className)}>
      <div className="flex flex-wrap items-start justify-between gap-2 px-5 pt-4 pb-3">
        <div className="min-w-0">
          <h2 className="text-[15px] font-semibold tracking-tight text-foreground khmer-safe">{title}</h2>
          {description && <p className="mt-0.5 text-xs text-muted-foreground khmer-safe">{description}</p>}
        </div>
        {actions}
      </div>
      {flush ? <div className="flex-1 border-t border-border">{children}</div> : <div className="flex-1 px-5 pb-5">{children}</div>}
    </Card>
  );
}
