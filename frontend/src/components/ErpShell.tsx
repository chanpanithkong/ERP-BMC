'use client';

import {
  ArrowDownUp,
  Bell,
  BookOpen,
  Building2,
  Calculator,
  CalendarDays,
  CheckSquare,
  ChevronDown,
  ChevronRight,
  Cpu,
  CreditCard,
  FileBarChart2,
  Landmark,
  Layers,
  LayoutDashboard,
  Lock,
  LogOut,
  Maximize2,
  Minimize2,
  Moon,
  Package,
  PanelLeft,
  Receipt,
  Search,
  Settings,
  ShieldCheck,
  ShoppingBag,
  ShoppingCart,
  Store,
  Sun,
  Users,
  Wallet,
  Warehouse,
} from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useEffect, useRef, useState } from 'react';
import { AccentName, TextSize, useTheme } from '@/components/Providers';
import { Link, usePathname, useRouter } from '@/i18n/routing';
import { apiFetch, clearAuthSession, getStoredUser } from '@/lib/api';
import { cn } from '@/lib/utils';

interface BranchItem {
  id: string;
  code: string;
  name_en: string;
  name_km: string;
}

const CONTROL = 'h-10 rounded-full border bg-card shadow-[0_1px_2px_0_rgb(0_0_0/0.04)]';

const ACCENTS: Record<AccentName, string> = {
  emerald: 'oklch(0.47 0.095 168)',
  blue: 'oklch(0.5 0.16 255)',
  violet: 'oklch(0.5 0.18 295)',
  amber: 'oklch(0.55 0.13 60)',
  rose: 'oklch(0.52 0.17 12)',
  slate: 'oklch(0.42 0.04 255)',
};

export function ErpShell({ children }: { children: React.ReactNode }) {
  const t = useTranslations();
  const locale = useLocale();
  const pathname = usePathname();
  const router = useRouter();
  const { theme, accent, textSize, setTheme, setAccent, setTextSize } = useTheme();

  const [collapsed, setCollapsed] = useState(false);
  const [closedSections, setClosedSections] = useState<Record<string, boolean>>({});
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [user, setUser] = useState<ReturnType<typeof getStoredUser>>(null);
  const [branches, setBranches] = useState<BranchItem[]>([]);
  const [activeBranch, setActiveBranch] = useState<string>('');
  const [unreadCount, setUnreadCount] = useState<number>(0);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchFocused, setSearchFocused] = useState(false);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const searchInputRef = useRef<HTMLInputElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    setCollapsed(localStorage.getItem('sme_erp.sidebar') === 'collapsed');
    const u = getStoredUser();
    if (!u) {
      router.replace('/login');
      return;
    }
    setUser(u);
    apiFetch<BranchItem[]>('/org/branches')
      .then((list) => {
        setBranches(list);
        const saved = localStorage.getItem('sme_erp_branch_id');
        if (saved && list.some((b) => b.id === saved)) setActiveBranch(saved);
        else if (list[0]) {
          setActiveBranch(list[0].id);
          localStorage.setItem('sme_erp_branch_id', list[0].id);
        }
      })
      .catch(() => {});
    apiFetch<Array<{ is_read: boolean }>>('/notifications')
      .then((rows) => setUnreadCount(rows.filter((n) => !n.is_read).length))
      .catch(() => {});
  }, [router]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    const onClickOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setUserMenuOpen(false);
      }
    };
    window.addEventListener('keydown', onKey);
    document.addEventListener('mousedown', onClickOutside);
    return () => {
      window.removeEventListener('keydown', onKey);
      document.removeEventListener('mousedown', onClickOutside);
    };
  }, []);

  const navGroups = [
    {
      key: 'overview',
      label: t('shell.sections.overview'),
      items: [
        { href: '/dashboard', label: t('nav.dashboard'), icon: LayoutDashboard },
        { href: '/approvals', label: t('nav.approvals'), icon: CheckSquare },
        { href: '/notifications', label: t('nav.notifications'), icon: Bell },
      ],
    },
    {
      key: 'commercial',
      label: t('shell.sections.commercial'),
      items: [
        { href: '/pos', label: t('nav.pos'), icon: Store },
        { href: '/sales', label: t('nav.sales'), icon: ShoppingCart },
        { href: '/crm', label: t('nav.crm'), icon: Users },
      ],
    },
    {
      key: 'supply',
      label: t('shell.sections.supply'),
      items: [
        { href: '/purchasing', label: t('nav.purchasing'), icon: ShoppingBag },
        { href: '/inventory', label: t('nav.inventory'), icon: Package },
        { href: '/warehouse', label: t('nav.warehouse'), icon: Warehouse },
        { href: '/master-data', label: t('nav.masterData'), icon: BookOpen },
      ],
    },
    {
      key: 'finance',
      label: t('shell.sections.finance'),
      items: [
        { href: '/accounting', label: t('nav.accounting'), icon: Calculator },
        { href: '/receivables', label: t('nav.receivables'), icon: ArrowDownUp },
        { href: '/payables', label: t('nav.payables'), icon: CreditCard },
        { href: '/cash', label: t('nav.cash'), icon: Landmark },
        { href: '/assets', label: t('nav.assets'), icon: Layers },
        { href: '/hr-payroll', label: t('nav.hrPayroll'), icon: Wallet },
        { href: '/expenses', label: t('nav.expenses'), icon: Receipt },
      ],
    },
    {
      key: 'governance',
      label: t('shell.sections.governance'),
      items: [
        { href: '/reports', label: t('nav.reports'), icon: FileBarChart2 },
        { href: '/enterprise', label: t('nav.enterpriseOpt'), icon: Cpu },
        { href: '/org', label: t('nav.org'), icon: Building2 },
        { href: '/admin', label: t('nav.admin'), icon: Settings },
        { href: '/account/security', label: t('nav.security'), icon: Lock },
        { href: '/platform/tenants', label: t('nav.platform'), icon: ShieldCheck },
      ],
    },
  ];

  const flatItems = navGroups.flatMap((g) => g.items.map((i) => ({ ...i, section: g.label })));
  const searchItems = [
    ...flatItems,
    { href: '/sales/orders', label: 'Sales Orders', icon: ShoppingCart, section: 'Sales' },
    { href: '/sales/invoices', label: 'Sales Invoices', icon: ShoppingCart, section: 'Sales' },
    { href: '/sales/returns', label: 'Sales Returns (PR-03)', icon: ShoppingCart, section: 'Sales' },
    { href: '/purchasing/rfqs', label: 'Purchasing RFQs', icon: ShoppingBag, section: 'Purchasing' },
    { href: '/purchasing/landed-costs', label: 'Landed Costs (PR-17)', icon: ShoppingBag, section: 'Purchasing' },
    { href: '/warehouse/counts', label: 'Cycle Counts (PR-14)', icon: Warehouse, section: 'Warehouse' },
    { href: '/warehouse/transfers', label: 'Warehouse Transfers', icon: Warehouse, section: 'Warehouse' },
    { href: '/inventory/lots', label: 'Inventory Lots & Batches', icon: Warehouse, section: 'Inventory' },
    { href: '/inventory/reorder', label: 'Reorder Point Alerts', icon: Warehouse, section: 'Inventory' },
    { href: '/accounting/journals', label: 'Journal Entries', icon: Calculator, section: 'Accounting' },
    { href: '/accounting/posting-rules', label: '28 GL Posting Rules', icon: Calculator, section: 'Accounting' },
    { href: '/accounting/reports', label: 'Financial Reports (32)', icon: FileBarChart2, section: 'Accounting' },
    { href: '/hr/employees', label: 'Employees Directory', icon: Users, section: 'HR' },
    { href: '/hr/contracts', label: 'Employment Contracts', icon: Users, section: 'HR' },
    { href: '/hr/holidays', label: 'Public Holidays (KH)', icon: Users, section: 'HR' },
    { href: '/payroll/runs', label: 'Payroll Runs (ToS/NSSF)', icon: Wallet, section: 'Payroll' },
    { href: '/payroll/statutory', label: 'Statutory ToS & NSSF', icon: Wallet, section: 'Payroll' },
    { href: '/expenses/claims', label: 'Expense Claims', icon: Receipt, section: 'Expenses' },
    { href: '/expenses/budgets', label: 'Expense Budgets', icon: Receipt, section: 'Expenses' },
    { href: '/manufacturing/boms', label: 'Bills of Materials (BOM)', icon: Cpu, section: 'Manufacturing' },
    { href: '/manufacturing/work-orders', label: 'Work Orders', icon: Cpu, section: 'Manufacturing' },
    { href: '/projects/timesheets', label: 'Project Timesheets & Billing', icon: Cpu, section: 'Projects' },
    { href: '/approvals/setup', label: 'Approval Rules Setup', icon: Settings, section: 'Governance' },
    { href: '/crm/opportunities', label: 'CRM Opportunities', icon: Users, section: 'CRM' },
    { href: '/admin/audit-log', label: 'Audit Trail (SHA-256)', icon: Settings, section: 'Admin' },
    { href: '/admin/imports', label: 'Data Import Jobs', icon: Settings, section: 'Admin' },
  ];
  const currentItem = flatItems.find((i) => pathname === i.href || pathname.startsWith(`${i.href}/`));
  const selectedBranch = branches.find((b) => b.id === activeBranch) || branches[0];
  const displayName = user ? (locale === 'km' && user.full_name_km ? user.full_name_km : user.full_name_en) : '';
  const initials =
    displayName
      .split(/\s+/)
      .map((p) => p[0])
      .join('')
      .slice(0, 2)
      .toUpperCase() || 'ER';

  const toggleSidebar = () => {
    setCollapsed((prev) => {
      const next = !prev;
      localStorage.setItem('sme_erp.sidebar', next ? 'collapsed' : 'open');
      return next;
    });
  };

  const toggleSection = (key: string) => {
    setClosedSections((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const handleLogout = async () => {
    try {
      await apiFetch('/auth/logout', { method: 'POST' });
    } catch {
      // ignore
    }
    clearAuthSession();
    router.replace('/login');
  };

  const toggleFullscreen = async () => {
    try {
      if (document.fullscreenElement) {
        await document.exitFullscreen();
        setIsFullscreen(false);
      } else {
        await document.documentElement.requestFullscreen();
        setIsFullscreen(true);
      }
    } catch {
      // ignore
    }
  };

  const todayStr = new Date().toISOString().slice(0, 10);

  return (
    <div className="flex min-h-screen bg-sidebar text-foreground">
      <aside
        data-slot="sidebar"
        className={cn(
          'no-print sticky top-0 flex h-screen shrink-0 flex-col text-sidebar-foreground transition-[width] duration-200',
          collapsed ? 'w-[4rem]' : 'w-[17rem]'
        )}
      >
        <div
          className={cn(
            'flex h-16 shrink-0 items-center border-b border-sidebar-border px-3',
            collapsed && 'justify-center px-0'
          )}
        >
          <Link href="/dashboard" className="flex min-w-0 items-center gap-3 rounded-lg">
            <span className="relative grid size-9 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-primary to-primary/75 text-primary-foreground shadow-sm ring-1 ring-primary/20">
              <Building2 className="size-4.5" />
              <span className="absolute -right-0.5 -bottom-0.5 size-2.5 rounded-full border-2 border-sidebar bg-gold" aria-hidden />
            </span>
            {!collapsed && (
              <span className="min-w-0 leading-tight">
                <span className="block text-[15px] font-semibold tracking-tight text-foreground">{t('app.name')}</span>
                <span className="block truncate text-[11px] text-muted-foreground">{t('app.brandSub')}</span>
              </span>
            )}
          </Link>
        </div>

        <nav aria-label="Main" className="scrollbar-thin flex-1 overflow-y-auto px-2 pt-3 pb-3">
          {navGroups.map((group) => {
            const visibleItems = group.items.filter(
              (item) => !searchQuery || item.label.toLowerCase().includes(searchQuery.toLowerCase())
            );
            if (visibleItems.length === 0) return null;
            const open = collapsed || !closedSections[group.key] || visibleItems.some((i) => i.href === currentItem?.href);

            return (
              <div key={group.key} className="mt-3 first:mt-1">
                {collapsed ? (
                  <div className="mx-2 mb-1 h-px bg-sidebar-border first:hidden" />
                ) : (
                  <button
                    type="button"
                    onClick={() => toggleSection(group.key)}
                    className="flex w-full cursor-pointer items-center justify-between rounded-md px-2.5 py-1.5 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase hover:text-foreground"
                  >
                    <span>{group.label}</span>
                    <ChevronRight className={cn('size-3 transition-transform', open && 'rotate-90')} />
                  </button>
                )}

                {open && (
                  <ul className="mt-1 space-y-1">
                    {visibleItems.map((item) => {
                      const Icon = item.icon;
                      const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
                      return (
                        <li key={item.href}>
                          <Link
                            href={item.href}
                            title={collapsed ? item.label : undefined}
                            aria-current={active ? 'page' : undefined}
                            className={cn(
                              'group relative flex h-9 items-center gap-3 rounded-lg px-3 text-[13.5px] transition-colors hover:bg-sidebar-accent hover:text-sidebar-accent-foreground',
                              active &&
                                'bg-card font-medium text-foreground shadow-[0_1px_2px_0_rgb(0_0_0/0.06)] ring-1 ring-sidebar-border hover:bg-card',
                              collapsed && 'justify-center px-0'
                            )}
                          >
                            <Icon
                              className={cn(
                                'size-[17px] shrink-0 text-muted-foreground group-hover:text-sidebar-accent-foreground',
                                active && 'text-primary'
                              )}
                            />
                            {!collapsed && <span className="flex-1 truncate">{item.label}</span>}
                          </Link>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            );
          })}
        </nav>

        {!collapsed && user && (
          <div className="p-2 pt-1">
            <div className="rounded-xl border border-sidebar-border bg-background/70 px-3 py-2.5 shadow-[0_1px_2px_0_rgb(0_0_0/0.04)]">
              <div className="flex min-w-0 items-center gap-2">
                <span className="min-w-0 truncate text-sm font-semibold text-foreground" title={displayName}>
                  {displayName}
                </span>
                <span className="ml-auto flex shrink-0 gap-1">
                  <span className="rounded-md bg-sidebar-accent px-1.5 py-0.5 text-[10px] font-medium whitespace-nowrap text-sidebar-accent-foreground">
                    {user.roles[0]?.replace('_', ' ') || 'USER'}
                  </span>
                </span>
              </div>
              <div className="mt-2 flex items-baseline gap-2 border-t border-sidebar-border pt-2 text-xs">
                <span className="min-w-0 flex-1 truncate text-sidebar-foreground">
                  {selectedBranch
                    ? locale === 'km' && selectedBranch.name_km
                      ? selectedBranch.name_km
                      : selectedBranch.name_en
                    : 'PP-HQ'}
                </span>
                <span className="shrink-0 font-mono text-[10.5px] text-muted-foreground">
                  {selectedBranch?.code || 'PP-HQ'}
                </span>
              </div>
            </div>
          </div>
        )}
      </aside>

      <div className="flex min-w-0 flex-1 flex-col py-2 pr-2">
        <div className="flex min-h-[calc(100vh-1rem)] flex-1 flex-col overflow-hidden rounded-xl border bg-background shadow-[0_1px_3px_0_rgb(0_0_0/0.05)]">
          <header className="no-print sticky top-0 z-30 flex h-14 shrink-0 items-center gap-2 border-b bg-background/90 px-3 backdrop-blur lg:px-4">
            <button
              type="button"
              onClick={toggleSidebar}
              aria-label="Toggle sidebar"
              className="grid size-8 shrink-0 cursor-pointer place-items-center rounded-md text-muted-foreground hover:bg-accent hover:text-foreground"
            >
              <PanelLeft className="size-4" />
            </button>
            <div className="mx-1 h-4 w-px bg-border" />

            <nav aria-label="Location" className="hidden max-w-60 min-w-0 shrink items-center gap-1.5 text-sm xl:flex">
              <span className="hidden whitespace-nowrap text-muted-foreground 2xl:inline">
                {currentItem?.section || t('app.name')}
              </span>
              <ChevronRight className="hidden size-3.5 shrink-0 text-muted-foreground 2xl:block" />
              <span className="truncate font-medium">{currentItem?.label || t('nav.dashboard')}</span>
            </nav>

            <div className="hidden min-w-0 flex-1 justify-center px-2 lg:flex">
              <div className="relative w-full max-w-md min-w-0">
                <Search className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-muted-foreground" />
                <input
                  ref={searchInputRef}
                  value={searchQuery}
                  onFocus={() => setSearchFocused(true)}
                  onBlur={() => setTimeout(() => setSearchFocused(false), 150)}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && searchQuery.trim()) {
                      const hit = searchItems.find((i) => i.label.toLowerCase().includes(searchQuery.toLowerCase()) || i.href.includes(searchQuery.toLowerCase()));
                      if (hit) {
                        setSearchFocused(false);
                        setSearchQuery('');
                        router.push(hit.href);
                      }
                    }
                  }}
                  placeholder={t('app.searchPlaceholder')}
                  className={cn(CONTROL, 'w-full pr-14 pl-10 text-sm outline-none focus:border-ring')}
                />
                <kbd className="pointer-events-none absolute top-1/2 right-3 hidden -translate-y-1/2 rounded-md border bg-muted/60 px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground xl:block">
                  {t('shell.ctrlK')}
                </kbd>
                {searchFocused && searchQuery.trim() && (
                  <div className="absolute left-0 right-0 z-50 mt-1.5 max-h-72 overflow-y-auto rounded-xl border bg-popover p-1.5 shadow-xl">
                    {searchItems
                      .filter((i) => i.label.toLowerCase().includes(searchQuery.toLowerCase()) || i.href.includes(searchQuery.toLowerCase()))
                      .map((hit) => {
                        const HitIcon = hit.icon;
                        return (
                          <button
                            key={hit.href}
                            type="button"
                            onMouseDown={() => {
                              setSearchQuery('');
                              router.push(hit.href);
                            }}
                            className="flex w-full cursor-pointer items-center gap-2.5 rounded-lg px-2.5 py-2 text-left text-sm hover:bg-accent"
                          >
                            <HitIcon className="size-4 text-primary" />
                            <span className="font-medium">{hit.label}</span>
                            <span className="ml-auto text-xs text-muted-foreground">{hit.href}</span>
                          </button>
                        );
                      })}
                  </div>
                )}
              </div>
            </div>
            <div className="flex-1 lg:hidden" />

            <div className="flex shrink-0 items-center gap-2">
              <span className={cn(CONTROL, 'hidden items-center gap-2 pr-4 pl-3 whitespace-nowrap xl:flex')}>
                <CalendarDays className="size-4 text-muted-foreground" />
                <span className="leading-tight">
                  <span className="block text-[9.5px] font-medium tracking-wide text-muted-foreground uppercase">
                    {t('app.businessDate')}
                  </span>
                  <span className="block text-[12.5px] font-semibold text-foreground tabular">{todayStr}</span>
                </span>
              </span>

              {branches.length > 0 && (
                <select
                  value={activeBranch}
                  onChange={(e) => {
                    setActiveBranch(e.target.value);
                    localStorage.setItem('sme_erp_branch_id', e.target.value);
                  }}
                  aria-label={t('app.branch')}
                  className={cn(CONTROL, 'hidden px-3 text-xs font-medium outline-none md:block')}
                >
                  {branches.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.code} — {locale === 'km' && b.name_km ? b.name_km : b.name_en}
                    </option>
                  ))}
                </select>
              )}

              <div role="group" aria-label="Interface language" className={cn(CONTROL, 'hidden items-center gap-0.5 p-1 sm:flex')}>
                {(['en', 'km'] as const).map((l) => (
                  <button
                    key={l}
                    type="button"
                    aria-pressed={locale === l}
                    onClick={() => router.replace(pathname, { locale: l })}
                    className={cn(
                      'h-8 cursor-pointer rounded-full px-3 text-xs font-semibold transition-colors',
                      locale === l
                        ? 'bg-primary text-primary-foreground shadow-sm'
                        : 'text-muted-foreground hover:bg-accent hover:text-foreground'
                    )}
                  >
                    {l === 'en' ? 'EN' : <span lang="km">ខ្មែរ</span>}
                  </button>
                ))}
              </div>

              <Link
                href="/notifications"
                aria-label={t('nav.notifications')}
                className={cn(
                  CONTROL,
                  'relative grid size-10 shrink-0 place-items-center text-muted-foreground transition-colors hover:bg-accent hover:text-foreground'
                )}
              >
                <Bell className="size-[18px]" />
                {unreadCount > 0 && (
                  <span className="absolute -top-0.5 -right-0.5 grid size-4 place-items-center rounded-full bg-danger text-[9px] font-bold text-white">
                    {unreadCount > 9 ? '9+' : unreadCount}
                  </span>
                )}
              </Link>

              {user && (
                <div className="relative" ref={menuRef}>
                  <button
                    type="button"
                    onClick={() => setUserMenuOpen((o) => !o)}
                    className={cn(
                      CONTROL,
                      'flex shrink-0 cursor-pointer items-center gap-2.5 pl-1 transition-colors xl:pr-3 hover:bg-accent/60'
                    )}
                  >
                    <span className="relative grid size-8 shrink-0 place-items-center rounded-full bg-gradient-to-br from-primary to-primary/70 text-xs font-semibold text-primary-foreground">
                      {initials}
                      <span aria-hidden className="absolute -right-0.5 -bottom-0.5 size-2.5 rounded-full bg-success ring-2 ring-card" />
                    </span>
                    <span className="hidden max-w-40 min-w-0 text-left leading-tight xl:block">
                      <span className="block truncate text-sm font-semibold text-foreground">{displayName}</span>
                      <span className="block truncate text-[11px] text-muted-foreground">@{user.username}</span>
                    </span>
                    <ChevronDown className="hidden size-4 text-muted-foreground xl:block" />
                  </button>

                  {userMenuOpen && (
                    <div className="absolute right-0 z-50 mt-2 w-72 overflow-hidden rounded-xl border bg-popover text-popover-foreground shadow-xl">
                      <div className="flex items-center gap-3 bg-gradient-to-br from-primary/10 via-primary/5 to-transparent px-3.5 py-3">
                        <span className="grid size-10 shrink-0 place-items-center rounded-full bg-gradient-to-br from-primary to-primary/70 text-sm font-semibold text-primary-foreground">
                          {initials}
                        </span>
                        <div className="min-w-0 leading-tight">
                          <p className="truncate text-sm font-semibold text-foreground">{displayName}</p>
                          <p className="mt-0.5 truncate text-xs text-muted-foreground">{user.roles.join(', ')}</p>
                        </div>
                      </div>
                      <div className="h-px bg-border" />

                      <div className="space-y-2.5 px-3.5 py-3">
                        <p className="text-[10.5px] font-semibold tracking-wider text-muted-foreground uppercase">
                          {t('shell.display')}
                        </p>
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs text-muted-foreground">{t('shell.theme')}</span>
                          <div className="flex rounded-lg border bg-muted/40 p-0.5">
                            {(['light', 'dark'] as const).map((m) => (
                              <button
                                key={m}
                                type="button"
                                onClick={() => setTheme(m)}
                                className={cn(
                                  'flex h-6 cursor-pointer items-center gap-1 rounded-md px-2 text-xs font-medium',
                                  theme === m ? 'bg-card text-foreground shadow-sm ring-1 ring-border' : 'text-muted-foreground'
                                )}
                              >
                                {m === 'light' ? <Sun className="size-3.5" /> : <Moon className="size-3.5" />}
                                {t(`shell.${m}`)}
                              </button>
                            ))}
                          </div>
                        </div>

                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs text-muted-foreground">{t('shell.accent')}</span>
                          <div className="flex gap-1.5">
                            {(Object.keys(ACCENTS) as AccentName[]).map((a) => (
                              <button
                                key={a}
                                type="button"
                                aria-label={`${a} accent`}
                                onClick={() => setAccent(a)}
                                className={cn(
                                  'size-4 cursor-pointer rounded-full ring-offset-2 ring-offset-popover transition-shadow',
                                  accent === a && 'ring-2 ring-foreground/60'
                                )}
                                style={{ background: ACCENTS[a] }}
                              />
                            ))}
                          </div>
                        </div>

                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs text-muted-foreground">{t('shell.textSize')}</span>
                          <div className="flex rounded-lg border bg-muted/40 p-0.5">
                            {(['sm', 'md', 'lg', 'xl'] as TextSize[]).map((sz) => (
                              <button
                                key={sz}
                                type="button"
                                onClick={() => setTextSize(sz)}
                                className={cn(
                                  'flex h-6 cursor-pointer items-center rounded-md px-2 text-xs font-medium',
                                  textSize === sz ? 'bg-card text-foreground shadow-sm ring-1 ring-border' : 'text-muted-foreground'
                                )}
                              >
                                {sz.toUpperCase()}
                              </button>
                            ))}
                          </div>
                        </div>

                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs text-muted-foreground">{t('shell.fullscreen')}</span>
                          <button
                            type="button"
                            onClick={toggleFullscreen}
                            className="flex h-6 cursor-pointer items-center gap-1 rounded-md border bg-card px-2 text-xs font-medium hover:bg-accent"
                          >
                            {isFullscreen ? <Minimize2 className="size-3.5" /> : <Maximize2 className="size-3.5" />}
                            {isFullscreen ? t('shell.exit') : t('shell.enter')}
                          </button>
                        </div>
                      </div>

                      <div className="h-px bg-border" />
                      <div className="p-1.5 space-y-0.5">
                        <Link
                          href="/account/security"
                          onClick={() => setUserMenuOpen(false)}
                          className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-sm text-foreground hover:bg-accent"
                        >
                          <Lock className="size-4 text-primary" />
                          <span>{t('nav.security')}</span>
                        </Link>
                        <button
                          type="button"
                          onClick={handleLogout}
                          className="flex w-full cursor-pointer items-center gap-2 rounded-md px-2.5 py-2 text-sm text-danger hover:bg-danger-soft/50"
                        >
                          <LogOut className="size-4" />
                          <span>{t('app.logout')}</span>
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </header>

          <main className="scrollbar-thin flex-1 overflow-x-hidden px-4 py-6 lg:px-8">
            <div className="mx-auto w-full max-w-[1500px]">{children}</div>
          </main>
        </div>
      </div>
    </div>
  );
}
