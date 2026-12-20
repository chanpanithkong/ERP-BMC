'use client';

import {
  ArrowDownUp,
  Bell,
  BookOpen,
  Building2,
  Calculator,
  CalendarDays,
  Check,
  CheckCheck,
  CheckSquare,
  ChevronDown,
  ChevronRight,
  Coins,
  Cpu,
  CreditCard,
  FileBarChart2,
  Globe,
  Landmark,
  Layers,
  LayoutDashboard,
  Lock,
  LogOut,
  Maximize2,
  Menu,
  Minimize2,
  Moon,
  Package,
  PanelLeft,
  Plus,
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
import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { AccentName, TextSize, useTheme } from '@/components/Providers';
import { Modal, Tooltip } from '@/components/ui/primitives';
import { Link, usePathname, useRouter } from '@/i18n/routing';
import { apiFetch, clearAuthSession, getStoredUser } from '@/lib/api';
import { SRS_SCREENS } from '@/lib/srs-screens';
import { cn } from '@/lib/utils';

interface BranchItem {
  id: string;
  code: string;
  name_en: string;
  name_km: string;
}

interface NotificationRow {
  id: string;
  title?: string;
  body?: string;
  message?: string;
  is_read: boolean;
  created_at?: string;
}

interface ExchangeRateRow {
  from_currency?: string;
  to_currency?: string;
  currency_code?: string;
  rate?: string | number;
  exchange_rate?: string | number;
}

const CONTROL = 'h-10 rounded-full border border-border bg-card shadow-[0_1px_2px_0_rgb(0_0_0/0.04)]';

const ACCENTS: Record<AccentName, string> = {
  emerald: 'oklch(0.47 0.095 168)',
  blue: 'oklch(0.5 0.16 255)',
  violet: 'oklch(0.5 0.18 295)',
  amber: 'oklch(0.55 0.13 60)',
  rose: 'oklch(0.52 0.17 12)',
  slate: 'oklch(0.42 0.04 255)',
};

const DOC_PREFIX_ROUTES: Array<{ prefix: string; href: string; label: string; labelKm: string }> = [
  { prefix: 'INV-', href: '/sales/invoices', label: 'Sales Tax Invoices', labelKm: 'វិក្កយបត្រអាករលក់' },
  { prefix: 'SO-', href: '/sales/orders', label: 'Sales Orders', labelKm: 'ការបញ្ជាលក់' },
  { prefix: 'PO-', href: '/purchasing/orders', label: 'Purchase Orders', labelKm: 'ការបញ្ជាទិញ' },
  { prefix: 'PR-', href: '/purchasing/requests', label: 'Purchase Requisitions', labelKm: 'សំណើបញ្ជាទិញ' },
  { prefix: 'GRN-', href: '/purchasing/receipts', label: 'Goods Receipts', labelKm: 'ការទទួលទំនិញ' },
  { prefix: 'JE-', href: '/accounting/journals', label: 'Journal Entries', labelKm: 'ទិនានុប្បវត្តិគណនេយ្យ' },
  { prefix: 'EMP-', href: '/hr/employees', label: 'HR Employees', labelKm: 'បុគ្គលិក' },
  { prefix: 'LEAD-', href: '/crm/leads', label: 'CRM Leads', labelKm: 'អតិថិជនសក្តានុពល' },
  { prefix: 'WO-', href: '/manufacturing/work-orders', label: 'Manufacturing Work Orders', labelKm: 'បញ្ជាផលិតកម្ម' },
];

/**
 * RBAC UI permission check aligned with backend/app/core/rbac.py SRS_MODULE_ALIASES.
 */
function canAccessModule(
  user: ReturnType<typeof getStoredUser>,
  prefixes: string[],
  alwaysAllow = false
): boolean {
  if (!user) return false;
  if (alwaysAllow) return true;
  if (user.roles?.includes('SUPER_ADMIN') || user.permissions?.includes('*')) return true;
  const perms = user.permissions || [];
  return perms.some((perm) =>
    prefixes.some((px) => perm === px || perm.startsWith(`${px}.`) || perm.startsWith(`${px}:`))
  );
}

function useDismissPopover(
  open: boolean,
  ref: React.RefObject<HTMLElement | null>,
  onClose: () => void
) {
  useEffect(() => {
    if (!open) return;
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) onClose();
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    document.addEventListener('mousedown', onDown);
    window.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      window.removeEventListener('keydown', onKey);
    };
  }, [open, ref, onClose]);
}

const ShellMountedContext = createContext(false);
let savedSidebarScrollTop = 0;

const PUBLIC_SHELLLESS_ROUTES = ['/login', '/reset-password'];

export function AppShellBoundary({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const isPublic = PUBLIC_SHELLLESS_ROUTES.some(
    (p) => pathname === p || pathname.startsWith(`${p}/`)
  );
  if (isPublic) {
    return <>{children}</>;
  }
  return (
    <ShellMountedContext.Provider value={true}>
      <ErpShellFrame>{children}</ErpShellFrame>
    </ShellMountedContext.Provider>
  );
}

export function ErpShell({ children }: { children: React.ReactNode }) {
  const alreadyMounted = useContext(ShellMountedContext);
  if (alreadyMounted) {
    return <>{children}</>;
  }
  return (
    <ShellMountedContext.Provider value={true}>
      <ErpShellFrame>{children}</ErpShellFrame>
    </ShellMountedContext.Provider>
  );
}

function ErpShellFrame({ children }: { children: React.ReactNode }) {
  const t = useTranslations();
  const locale = useLocale();
  const pathname = usePathname();
  const router = useRouter();
  const { theme, accent, textSize, setTheme, setAccent, setTextSize } = useTheme();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [closedSections, setClosedSections] = useState<Record<string, boolean>>({});
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [quickOpen, setQuickOpen] = useState(false);
  const [branchOpen, setBranchOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [paletteQuery, setPaletteQuery] = useState('');

  const [user, setUser] = useState<ReturnType<typeof getStoredUser>>(null);
  const [branches, setBranches] = useState<BranchItem[]>([]);
  const [activeBranch, setActiveBranch] = useState<string>('ALL');
  const [notifications, setNotifications] = useState<NotificationRow[]>([]);
  const [lowStockAlerts, setLowStockAlerts] = useState<Array<{ sku: string; name_en: string; available: string }>>([]);
  const [pendingApprovals, setPendingApprovals] = useState<number>(0);
  const [khrRate, setKhrRate] = useState<number>(4050);
  const [isFullscreen, setIsFullscreen] = useState(false);

  const menuRef = useRef<HTMLDivElement>(null);
  const quickRef = useRef<HTMLDivElement>(null);
  const branchRef = useRef<HTMLDivElement>(null);
  const notifRef = useRef<HTMLDivElement>(null);
  const desktopNavRef = useRef<HTMLElement>(null);

  useLayoutEffect(() => {
    const navEl = desktopNavRef.current;
    if (!navEl) return;
    let targetTop = savedSidebarScrollTop;
    if (targetTop === 0) {
      try {
        targetTop = Number(sessionStorage.getItem('sme_erp.navScrollTop') || 0);
      } catch {
        // ignore
      }
    }
    if (targetTop > 0 && navEl.scrollTop !== targetTop) {
      navEl.scrollTop = targetTop;
    }
  }, [pathname]);

  useDismissPopover(userMenuOpen, menuRef, useCallback(() => setUserMenuOpen(false), []));
  useDismissPopover(quickOpen, quickRef, useCallback(() => setQuickOpen(false), []));
  useDismissPopover(branchOpen, branchRef, useCallback(() => setBranchOpen(false), []));
  useDismissPopover(notifOpen, notifRef, useCallback(() => setNotifOpen(false), []));

  const loadHeaderSignals = useCallback(() => {
    apiFetch<NotificationRow[]>('/notifications')
      .then((rows) => setNotifications(Array.isArray(rows) ? rows : []))
      .catch(() => {});

    apiFetch<{
      kpis?: { pending_approvals?: number };
      low_stock_alerts?: Array<{ sku: string; name_en: string; available: string }>;
    }>('/dashboard/summary')
      .then((sum) => {
        setPendingApprovals(Number(sum?.kpis?.pending_approvals || 0));
        setLowStockAlerts(sum?.low_stock_alerts ?? []);
      })
      .catch(() => {});

    apiFetch<ExchangeRateRow[]>('/mdm/exchange-rates')
      .then((rates) => {
        if (!Array.isArray(rates) || rates.length === 0) return;
        const hit = rates.find(
          (r) =>
            r.to_currency === 'KHR' ||
            r.from_currency === 'KHR' ||
            r.currency_code === 'KHR'
        );
        const val = Number(hit?.rate ?? hit?.exchange_rate ?? 0);
        if (val >= 3500 && val <= 5000) setKhrRate(val);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    setCollapsed(localStorage.getItem('sme_erp.sidebar') === 'collapsed');
    try {
      const savedClosed = localStorage.getItem('sme_erp.navClosed');
      if (savedClosed) setClosedSections(JSON.parse(savedClosed));
    } catch {
      // ignore
    }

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
        if (saved === 'ALL') {
          setActiveBranch('ALL');
        } else if (saved && list.some((b) => b.id === saved)) {
          setActiveBranch(saved);
        } else if (list[0]) {
          setActiveBranch(list[0].id);
          localStorage.setItem('sme_erp_branch_id', list[0].id);
        }
      })
      .catch(() => {});

    loadHeaderSignals();
  }, [router, loadHeaderSignals]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setPaletteOpen((v) => !v);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const navGroups = useMemo(() => {
    const raw = [
      {
        key: 'overview',
        label: t('shell.sections.overview'),
        items: [
          { href: '/dashboard', label: t('nav.dashboard'), icon: LayoutDashboard, perms: ['dashboard', 'dsh'], always: true },
          { href: '/approvals', label: t('nav.approvals'), icon: CheckSquare, perms: ['approvals', 'workflow', 'wf'] },
          { href: '/notifications', label: t('nav.notifications'), icon: Bell, perms: ['docs', 'ntf', 'notifications'], always: true },
        ],
      },
      {
        key: 'commercial',
        label: t('shell.sections.commercial'),
        items: [
          { href: '/pos', label: t('nav.pos'), icon: Store, perms: ['pos'] },
          { href: '/sales', label: t('nav.sales'), icon: ShoppingCart, perms: ['sales', 'sal'] },
          { href: '/crm', label: t('nav.crm'), icon: Users, perms: ['crm'] },
        ],
      },
      {
        key: 'supply',
        label: t('shell.sections.supply'),
        items: [
          { href: '/purchasing', label: t('nav.purchasing'), icon: ShoppingBag, perms: ['purchasing', 'pur'] },
          { href: '/inventory', label: t('nav.inventory'), icon: Package, perms: ['inventory', 'inv'] },
          { href: '/warehouse', label: t('nav.warehouse'), icon: Warehouse, perms: ['wms', 'warehouse'] },
          { href: '/master-data', label: t('nav.masterData'), icon: BookOpen, perms: ['mdm', 'master'] },
        ],
      },
      {
        key: 'finance',
        label: t('shell.sections.finance'),
        items: [
          { href: '/accounting', label: t('nav.accounting'), icon: Calculator, perms: ['accounting', 'gl'] },
          { href: '/accounting/accounts', label: locale === 'km' ? 'តារាងគណនី (COA)' : 'Chart of Accounts', icon: BookOpen, perms: ['accounting', 'gl'] },
          { href: '/accounting/opening', label: locale === 'km' ? 'សមតុល្យដើមគ្រា' : 'Opening Balances', icon: Coins, perms: ['accounting', 'gl'] },
          { href: '/receivables', label: t('nav.receivables'), icon: ArrowDownUp, perms: ['receivables', 'ar'] },
          { href: '/payables', label: t('nav.payables'), icon: CreditCard, perms: ['payables', 'ap'] },
          { href: '/cash', label: t('nav.cash'), icon: Landmark, perms: ['cash', 'banking', 'csh'] },
          { href: '/assets', label: t('nav.assets'), icon: Layers, perms: ['fixed_assets', 'assets', 'fa'] },
          { href: '/hr-payroll', label: t('nav.hrPayroll'), icon: Wallet, perms: ['hr', 'payroll', 'pay'] },
          { href: '/expenses', label: t('nav.expenses'), icon: Receipt, perms: ['expenses', 'exp'] },
        ],
      },
      {
        key: 'governance',
        label: t('shell.sections.governance'),
        items: [
          { href: '/reports', label: t('nav.reports'), icon: FileBarChart2, perms: ['reports', 'rpt'] },
          { href: '/enterprise', label: t('nav.enterpriseOpt'), icon: Cpu, perms: ['mfg', 'manufacturing', 'projects', 'prj'] },
          { href: '/org', label: t('nav.org'), icon: Building2, perms: ['org'] },
          { href: '/org/fiscal-calendar', label: locale === 'km' ? 'ប្រតិទិនសារពើពន្ធ' : 'Fiscal Calendar', icon: CalendarDays, perms: ['org', 'accounting', 'gl'] },
          { href: '/approvals/setup', label: locale === 'km' ? 'ក្បួនអនុម័ត (Workflow)' : 'Approval Rules', icon: CheckCheck, perms: ['approvals', 'workflow', 'wf'] },
          { href: '/admin/users', label: locale === 'km' ? 'អ្នកប្រើប្រាស់ (Users)' : 'Users & Access', icon: Users, perms: ['iam', 'auth'] },
          { href: '/admin/user-roles', label: locale === 'km' ? 'ការផ្គូផ្គងតួនាទី' : 'User Roles', icon: ShieldCheck, perms: ['iam', 'auth'] },
          { href: '/admin/roles', label: locale === 'km' ? 'តារាងសិទ្ធិ RBAC' : 'RBAC Matrix', icon: ShieldCheck, perms: ['iam', 'auth'] },
          { href: '/admin/audit-log', label: locale === 'km' ? 'កំណត់ត្រាសវនកម្ម' : 'Audit Log', icon: FileBarChart2, perms: ['system', 'adm', 'iam'] },
          { href: '/admin', label: t('nav.admin'), icon: Settings, perms: ['system', 'adm', 'iam'] },
          { href: '/account/security', label: t('nav.security'), icon: Lock, perms: ['auth'], always: true },
          { href: '/platform/tenants', label: t('nav.platform'), icon: Globe, perms: ['platform', 'system'] },
        ],
      },
    ];
    if (!user) return raw;
    return raw
      .map((g) => ({
        ...g,
        items: g.items.filter((it) => canAccessModule(user, it.perms, Boolean(it.always))),
      }))
      .filter((g) => g.items.length > 0);
  }, [t, locale, user]);

  const quickCreateLinks = useMemo(() => {
    const raw = [
      {
        href: '/crm/leads/new',
        label: locale === 'km' ? 'បង្កើតអតិថិជនសក្តានុពល (CRM)' : 'New CRM Lead',
        sub: 'UI-CRM-01',
        icon: Users,
        perms: ['crm'],
      },
      {
        href: '/sales/orders/new',
        label: locale === 'km' ? 'បង្កើតបញ្ជាលក់ថ្មី' : 'New Sales Order',
        sub: 'UI-SAL-01',
        icon: ShoppingCart,
        perms: ['sales', 'sal'],
      },
      {
        href: '/purchasing/requests/new',
        label: locale === 'km' ? 'បង្កើតសំណើទិញ (PR)' : 'New Purchase Request',
        sub: 'UI-PUR-01',
        icon: ShoppingBag,
        perms: ['purchasing', 'pur'],
      },
      {
        href: '/pos',
        label: locale === 'km' ? 'បើកបញ្ជរលក់ POS / KHQR' : 'Open POS Terminal',
        sub: 'UI-POS-01',
        icon: Store,
        perms: ['pos'],
      },
      {
        href: '/accounting/journals/new',
        label: locale === 'km' ? 'បង្កើតទិនានុប្បវត្តិគណនេយ្យ' : 'New Journal Entry',
        sub: 'UI-ACC-02',
        icon: Calculator,
        perms: ['accounting', 'gl'],
      },
      {
        href: '/hr/employees/new',
        label: locale === 'km' ? 'ចុះឈ្មោះបុគ្គលិកថ្មី' : 'New Employee Record',
        sub: 'UI-HR-01',
        icon: Building2,
        perms: ['hr'],
      },
    ];
    if (!user) return raw;
    return raw.filter((it) => canAccessModule(user, it.perms));
  }, [locale, user]);

  const flatItems = useMemo(
    () => navGroups.flatMap((g) => g.items.map((i) => ({ ...i, section: g.label }))),
    [navGroups]
  );

  const searchItems = useMemo(() => {
    const modPrefixForSrs = (route: string): string[] => {
      if (route.startsWith('/admin/roles') || route.startsWith('/admin/users') || route.startsWith('/admin/user-roles')) return ['iam', 'auth'];
      if (route.startsWith('/admin')) return ['system', 'adm', 'iam'];
      if (route.startsWith('/org')) return ['org'];
      if (route.startsWith('/master') || route.startsWith('/mdm')) return ['mdm', 'master'];
      if (route.startsWith('/crm')) return ['crm'];
      if (route.startsWith('/sales')) return ['sales', 'sal'];
      if (route.startsWith('/purchasing')) return ['purchasing', 'pur'];
      if (route.startsWith('/pos')) return ['pos'];
      if (route.startsWith('/inventory')) return ['inventory', 'inv'];
      if (route.startsWith('/warehouse')) return ['wms', 'warehouse'];
      if (route.startsWith('/manufacturing')) return ['mfg', 'manufacturing'];
      if (route.startsWith('/projects')) return ['projects', 'prj'];
      if (route.startsWith('/accounting')) return ['accounting', 'gl'];
      if (route.startsWith('/receivables')) return ['receivables', 'ar'];
      if (route.startsWith('/payables')) return ['payables', 'ap'];
      if (route.startsWith('/cash')) return ['cash', 'banking', 'csh'];
      if (route.startsWith('/hr')) return ['hr'];
      if (route.startsWith('/payroll')) return ['payroll', 'pay'];
      if (route.startsWith('/fixed-assets') || route.startsWith('/assets')) return ['fixed_assets', 'assets', 'fa'];
      if (route.startsWith('/expenses')) return ['expenses', 'exp'];
      if (route.startsWith('/approvals')) return ['approvals', 'workflow', 'wf'];
      if (route.startsWith('/reports')) return ['reports', 'rpt'];
      if (route.startsWith('/platform')) return ['platform', 'system'];
      return ['dashboard'];
    };
    const srsEntries = Object.values(SRS_SCREENS)
      .filter((s) => !flatItems.some((f) => f.href === s.route))
      .filter((s) => !user || canAccessModule(user, modPrefixForSrs(s.route)))
      .map((s) => ({
        href: s.route,
        label: locale === 'km' ? `${s.titleKm} (${s.id})` : `${s.titleEn} (${s.id})`,
        icon: FileBarChart2,
        section: s.module,
      }));
    return [...flatItems, ...srsEntries];
  }, [flatItems, locale, user]);

  const docJumpHit = useMemo(() => {
    const upper = paletteQuery.trim().toUpperCase();
    if (!upper) return null;
    return DOC_PREFIX_ROUTES.find((d) => upper.startsWith(d.prefix)) ?? null;
  }, [paletteQuery]);

  const paletteHits = useMemo(() => {
    const q = paletteQuery.trim().toLowerCase();
    if (!q) return searchItems.slice(0, 14);
    return searchItems
      .filter(
        (i) =>
          i.label.toLowerCase().includes(q) ||
          i.href.toLowerCase().includes(q) ||
          i.section.toLowerCase().includes(q)
      )
      .slice(0, 24);
  }, [paletteQuery, searchItems]);

  const isItemActive = useCallback(
    (href: string) => {
      if (pathname === href) return true;
      if (!pathname.startsWith(`${href}/`)) return false;
      // Do not mark parent href active if a more-specific sidebar item matches
      return !flatItems.some(
        (other) =>
          other.href !== href &&
          other.href.startsWith(`${href}/`) &&
          (pathname === other.href || pathname.startsWith(`${other.href}/`))
      );
    },
    [pathname, flatItems]
  );

  const currentItem =
    flatItems.find((i) => isItemActive(i.href)) ||
    searchItems.find((i) => pathname === i.href || pathname.startsWith(`${i.href}/`));

  const selectedBranch = branches.find((b) => b.id === activeBranch);
  const displayName = user ? (locale === 'km' && user.full_name_km ? user.full_name_km : user.full_name_en) : '';
  const initials =
    displayName
      .split(/\s+/)
      .map((p) => p[0])
      .join('')
      .slice(0, 2)
      .toUpperCase() || 'ER';

  const unreadNotifs = notifications.filter((n) => !n.is_read);
  const totalBadgeCount =
    unreadNotifs.length + (pendingApprovals > 0 ? 1 : 0) + Math.min(lowStockAlerts.length, 5);

  const toggleSidebar = () => {
    setCollapsed((prev) => {
      const next = !prev;
      localStorage.setItem('sme_erp.sidebar', next ? 'collapsed' : 'open');
      return next;
    });
  };

  const toggleSection = (key: string) => {
    setClosedSections((prev) => {
      const next = { ...prev, [key]: !prev[key] };
      try {
        localStorage.setItem('sme_erp.navClosed', JSON.stringify(next));
      } catch {
        // ignore
      }
      return next;
    });
  };

  const handleSelectBranch = async (branchId: string) => {
    setActiveBranch(branchId);
    setBranchOpen(false);
    if (branchId === 'ALL') {
      localStorage.removeItem('sme_erp_branch_id');
      return;
    }
    localStorage.setItem('sme_erp_branch_id', branchId);
    try {
      await apiFetch('/auth/switch', {
        method: 'POST',
        body: JSON.stringify({ branch_id: branchId }),
      });
    } catch {
      // branch header X-Branch-ID still scopes API requests cleanly
    }
  };

  const markAllNotificationsRead = async () => {
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    try {
      await Promise.allSettled(
        unreadNotifs.slice(0, 10).map((n) =>
          apiFetch(`/notifications/${n.id}/read`, { method: 'POST' })
        )
      );
    } catch {
      // ignore
    }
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

  const renderSidebarContent = (isMobileDrawer = false) => {
    const isMini = collapsed && !isMobileDrawer;
    return (
      <>
        <div
          className={cn(
            'flex h-16 shrink-0 items-center border-b border-sidebar-border px-3',
            isMini && 'justify-center px-0'
          )}
        >
          <Link
            href="/dashboard"
            onClick={() => setMobileOpen(false)}
            className="flex min-w-0 items-center gap-3 rounded-lg"
          >
            <span className="relative grid size-9 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-primary to-primary/75 text-primary-foreground shadow-sm ring-1 ring-primary/20">
              <Building2 className="size-4.5" />
              <span
                className="absolute -right-0.5 -bottom-0.5 size-2.5 rounded-full border-2 border-sidebar bg-gold"
                aria-hidden
              />
            </span>
            {!isMini && (
              <span className="min-w-0 leading-tight">
                <span className="block text-[15px] font-semibold tracking-tight text-foreground">
                  {t('app.name')}
                </span>
                <span className="block truncate text-[11px] text-muted-foreground">{t('app.brandSub')}</span>
              </span>
            )}
          </Link>
        </div>

        <nav
          ref={isMobileDrawer ? undefined : desktopNavRef}
          onScroll={
            isMobileDrawer
              ? undefined
              : (e) => {
                  savedSidebarScrollTop = e.currentTarget.scrollTop;
                  try {
                    sessionStorage.setItem('sme_erp.navScrollTop', String(savedSidebarScrollTop));
                  } catch {
                    // ignore
                  }
                }
          }
          aria-label="Main"
          className="scrollbar-thin flex-1 overflow-y-auto px-2 pt-3 pb-3"
        >
          {navGroups.map((group) => {
            const open =
              isMini || !closedSections[group.key] || group.items.some((i) => isItemActive(i.href));

            return (
              <div key={group.key} className="mt-3 first:mt-1">
                {isMini ? (
                  <div className="mx-2 mb-1 h-px bg-sidebar-border first:hidden" />
                ) : (
                  <button
                    type="button"
                    onClick={() => toggleSection(group.key)}
                    className="flex w-full cursor-pointer items-center justify-between rounded-md px-2.5 py-1.5 text-xs font-semibold tracking-wider text-muted-foreground uppercase hover:text-foreground khmer-safe"
                  >
                    <span>{group.label}</span>
                    <ChevronRight className={cn('size-3 transition-transform', open && 'rotate-90')} />
                  </button>
                )}

                {open && (
                  <ul className="mt-1 space-y-1">
                    {group.items.map((item) => {
                      const Icon = item.icon;
                      const active = isItemActive(item.href);
                      const linkNode = (
                        <Link
                          href={item.href}
                          onClick={() => {
                            if (!isMobileDrawer && desktopNavRef.current) {
                              savedSidebarScrollTop = desktopNavRef.current.scrollTop;
                            }
                            setMobileOpen(false);
                          }}
                          aria-current={active ? 'page' : undefined}
                          aria-label={isMini ? item.label : undefined}
                          className={cn(
                            'group relative flex h-10 items-center gap-3 rounded-lg px-3 text-[0.9rem] transition-colors hover:bg-sidebar-accent hover:text-sidebar-accent-foreground khmer-safe',
                            active &&
                              'bg-card font-medium text-foreground shadow-[0_1px_2px_0_rgb(0_0_0/0.06)] ring-1 ring-sidebar-border hover:bg-card',
                            isMini && 'justify-center px-0'
                          )}
                        >
                          <Icon
                            className={cn(
                              'size-[18px] shrink-0 text-muted-foreground group-hover:text-sidebar-accent-foreground',
                              active && 'text-primary'
                            )}
                          />
                          {!isMini && <span className="flex-1 truncate">{item.label}</span>}
                        </Link>
                      );

                      return (
                        <li key={item.href}>
                          {isMini ? (
                            <Tooltip content={item.label} side="right">
                              {linkNode}
                            </Tooltip>
                          ) : (
                            linkNode
                          )}
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            );
          })}
        </nav>

        {!isMini && user && (
          <div className="p-2 pt-1">
            <div className="rounded-xl border border-sidebar-border bg-background/70 px-3 py-2.5 shadow-[0_1px_2px_0_rgb(0_0_0/0.04)]">
              <div className="flex min-w-0 items-center gap-2">
                <span className="min-w-0 truncate text-sm font-semibold text-foreground" title={displayName}>
                  {displayName}
                </span>
                <span className="ml-auto flex shrink-0 gap-1">
                  <span className="rounded-md bg-sidebar-accent px-1.5 py-0.5 text-[10px] font-medium whitespace-nowrap text-sidebar-accent-foreground">
                    {user.roles[0]?.replaceAll('_', ' ') || 'USER'}
                  </span>
                </span>
              </div>
              <div className="mt-2 flex items-baseline gap-2 border-t border-sidebar-border pt-2 text-xs">
                <span className="min-w-0 flex-1 truncate text-sidebar-foreground">
                  {activeBranch === 'ALL'
                    ? locale === 'km'
                      ? 'គ្រប់សាខាទាំងអស់'
                      : 'All Branches'
                    : selectedBranch
                    ? locale === 'km' && selectedBranch.name_km
                      ? selectedBranch.name_km
                      : selectedBranch.name_en
                    : 'PP-HQ'}
                </span>
                <span className="shrink-0 font-mono text-[10.5px] text-muted-foreground">
                  {activeBranch === 'ALL' ? 'ALL' : selectedBranch?.code || 'PP-HQ'}
                </span>
              </div>
            </div>
          </div>
        )}
      </>
    );
  };

  return (
    <div className="flex min-h-screen bg-sidebar text-foreground">
      {/* Mobile Slide-Over Sidebar Drawer */}
      {mobileOpen && (
        <div
          className="no-print fixed inset-0 z-50 flex lg:hidden"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) setMobileOpen(false);
          }}
        >
          <div className="fixed inset-0 bg-black/50 backdrop-blur-sm" aria-hidden />
          <aside className="relative z-10 flex h-full w-[17.5rem] flex-col border-r border-sidebar-border bg-sidebar text-sidebar-foreground shadow-2xl">
            {renderSidebarContent(true)}
          </aside>
        </div>
      )}

      {/* Desktop Collapsible Sidebar */}
      <aside
        data-slot="sidebar"
        className={cn(
          'no-print sticky top-0 hidden h-screen shrink-0 flex-col text-sidebar-foreground transition-[width] duration-200 lg:flex',
          collapsed ? 'w-[4rem]' : 'w-[17rem]'
        )}
      >
        {renderSidebarContent(false)}
      </aside>

      {/* Framed Surface Shell */}
      <div className="flex min-w-0 flex-1 flex-col lg:py-2 lg:pr-2">
        <div className="flex min-h-screen flex-1 flex-col overflow-hidden bg-background shadow-[0_1px_3px_0_rgb(0_0_0/0.05)] lg:min-h-[calc(100vh-1rem)] lg:rounded-xl lg:border lg:border-border">
          <header className="no-print sticky top-0 z-30 flex h-14 shrink-0 items-center gap-2 border-b border-border bg-background/90 px-3 backdrop-blur supports-[backdrop-filter]:bg-background/75 lg:px-5">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className="grid size-8 shrink-0 cursor-pointer place-items-center rounded-md text-muted-foreground hover:bg-accent hover:text-foreground lg:hidden"
            >
              <Menu className="size-4" />
            </button>

            <Tooltip content={collapsed ? 'Expand sidebar' : 'Collapse sidebar'} side="bottom">
              <button
                type="button"
                onClick={toggleSidebar}
                aria-label="Toggle sidebar"
                className="hidden size-8 shrink-0 cursor-pointer place-items-center rounded-md text-muted-foreground hover:bg-accent hover:text-foreground lg:grid"
              >
                <PanelLeft className="size-4" />
              </button>
            </Tooltip>

            <div className="mx-0.5 hidden h-4 w-px bg-border lg:block" />

            {/* Breadcrumb */}
            <nav aria-label="Location" className="hidden max-w-60 min-w-0 shrink items-center gap-1.5 text-sm xl:flex">
              <span className="hidden whitespace-nowrap text-muted-foreground 2xl:inline">
                {currentItem?.section || t('app.name')}
              </span>
              <ChevronRight className="hidden size-3.5 shrink-0 text-muted-foreground 2xl:block" />
              <span className="truncate font-medium">{currentItem?.label || t('nav.dashboard')}</span>
            </nav>

            {/* Command Palette Search Trigger Pill */}
            <div className="flex min-w-0 flex-1 justify-center px-1 sm:px-2">
              <button
                type="button"
                onClick={() => {
                  setPaletteQuery('');
                  setPaletteOpen(true);
                }}
                aria-label="Open command search (Ctrl+K)"
                className={cn(
                  CONTROL,
                  'flex w-full max-w-md cursor-pointer items-center gap-2.5 px-3.5 text-left text-xs text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground'
                )}
              >
                <Search className="size-3.5 shrink-0 text-muted-foreground" />
                <span className="flex-1 truncate">{t('app.searchPlaceholder')}</span>
                <kbd className="hidden rounded-md border bg-muted/60 px-1.5 py-0.5 font-mono text-[10px] font-medium text-muted-foreground sm:inline-block">
                  {t('shell.ctrlK')}
                </kbd>
              </button>
            </div>

            <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">
              {/* + Quick Create Primary Header Dropdown */}
              {quickCreateLinks.length > 0 && (
              <div className="relative" ref={quickRef}>
                <Tooltip content="Quick-create ERP transactions & records" side="bottom">
                  <button
                    type="button"
                    onClick={() => setQuickOpen((v) => !v)}
                    aria-expanded={quickOpen}
                    aria-haspopup="menu"
                    className="inline-flex h-10 cursor-pointer items-center gap-1.5 rounded-full bg-primary px-3.5 text-xs font-semibold text-primary-foreground shadow-[0_1px_2px_0_rgb(0_0_0/0.08)] transition-all hover:bg-primary/90 active:scale-[0.98]"
                  >
                    <Plus className="size-3.5" />
                    <span className="hidden md:inline">{locale === 'km' ? 'បង្កើតរហ័ស' : 'Quick Create'}</span>
                    <ChevronDown className={cn('hidden size-3 transition-transform md:inline', quickOpen && 'rotate-180')} />
                  </button>
                </Tooltip>

                {quickOpen && (
                  <div
                    role="menu"
                    className="absolute right-0 z-50 mt-2 w-64 overflow-hidden rounded-xl border border-border bg-popover text-popover-foreground shadow-xl"
                  >
                    <div className="border-b border-border bg-muted/40 px-3.5 py-2 text-[11px] font-semibold tracking-wider text-muted-foreground uppercase khmer-safe">
                      {locale === 'km' ? 'បង្កើតប្រតិបត្តិការថ្មី' : 'Quick Create Actions'}
                    </div>
                    <div className="p-1.5">
                    {quickCreateLinks.map((item) => {
                      const QIcon = item.icon;
                      return (
                        <Link
                          key={item.href}
                          href={item.href}
                          onClick={() => setQuickOpen(false)}
                          className="flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs transition-colors hover:bg-accent"
                        >
                          <span className="grid size-7 shrink-0 place-items-center rounded-lg bg-accent text-primary">
                            <QIcon className="size-3.5" />
                          </span>
                          <span className="min-w-0 flex-1">
                            <span className="block truncate font-medium text-foreground khmer-safe">{item.label}</span>
                            <span className="block font-mono text-[10px] text-muted-foreground">{item.sub}</span>
                          </span>
                        </Link>
                      );
                    })}
                    </div>
                  </div>
                )}
              </div>
              )}

              {/* Active USD/KHR Exchange Rate Pill */}
              <Tooltip content="Active NBC / GDT Dual-Currency Exchange Rate (USD → KHR)" side="bottom">
                <Link
                  href="/master/currencies"
                  className="hidden h-10 items-center gap-1.5 rounded-full border border-success/25 bg-success-soft/70 px-3.5 text-xs font-semibold text-success tabular transition-colors hover:bg-success-soft 2xl:inline-flex"
                >
                  <Coins className="size-3.5" />
                  <span>$1 = ៛{khrRate.toLocaleString()}</span>
                </Link>
              </Tooltip>

              {/* Business Date Pill */}
              <span className={cn(CONTROL, 'hidden items-center gap-2 pr-3.5 pl-3 whitespace-nowrap 2xl:flex')}>
                <CalendarDays className="size-3.5 text-muted-foreground" />
                <span className="text-xs font-semibold text-foreground tabular">{todayStr}</span>
              </span>

              {/* Custom Rich BranchSwitcher Popover (Replaces raw native <select>) */}
              {branches.length > 0 && (
                <div className="relative hidden md:block" ref={branchRef}>
                  <Tooltip content={t('app.branch')} side="bottom">
                    <button
                      type="button"
                      onClick={() => setBranchOpen((v) => !v)}
                      aria-haspopup="listbox"
                      aria-expanded={branchOpen}
                      aria-label={t('app.branch')}
                      className={cn(
                        CONTROL,
                        'inline-flex cursor-pointer items-center gap-2 px-3 text-xs font-medium text-foreground transition-colors hover:border-primary/40'
                      )}
                    >
                      <Building2 className="size-3.5 text-primary" />
                      <span className="font-mono text-[11px] font-bold text-primary">
                        {activeBranch === 'ALL' ? 'ALL' : selectedBranch?.code || 'HQ'}
                      </span>
                      <span className="hidden max-w-28 truncate lg:inline">
                        {activeBranch === 'ALL'
                          ? locale === 'km'
                            ? 'គ្រប់សាខា'
                            : 'All Branches'
                          : selectedBranch
                          ? locale === 'km' && selectedBranch.name_km
                            ? selectedBranch.name_km
                            : selectedBranch.name_en
                          : ''}
                      </span>
                      <ChevronDown className={cn('size-3.5 text-muted-foreground transition-transform', branchOpen && 'rotate-180')} />
                    </button>
                  </Tooltip>

                  {branchOpen && (
                    <div
                      role="listbox"
                      className="absolute right-0 z-50 mt-2 w-72 overflow-hidden rounded-xl border border-border bg-popover p-1.5 text-popover-foreground shadow-xl"
                    >
                      <div className="px-2.5 py-1.5 text-[10px] font-semibold tracking-wider text-muted-foreground uppercase">
                        {locale === 'km' ? 'ប្តូរសាខាប្រតិបត្តិការ' : 'Operating Branch Context'}
                      </div>
                      <button
                        type="button"
                        role="option"
                        aria-selected={activeBranch === 'ALL'}
                        onClick={() => handleSelectBranch('ALL')}
                        className={cn(
                          'flex w-full cursor-pointer items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-left text-xs transition-colors',
                          activeBranch === 'ALL' ? 'bg-accent font-semibold text-primary' : 'hover:bg-muted/70'
                        )}
                      >
                        <div className="flex items-center gap-2">
                          <span className="rounded bg-primary/15 px-1.5 py-0.5 font-mono text-[10px] font-bold text-primary">
                            ALL
                          </span>
                          <span>{locale === 'km' ? 'គ្រប់សាខាទាំងអស់ (Consolidated)' : 'All Branches (Consolidated)'}</span>
                        </div>
                        {activeBranch === 'ALL' && <Check className="size-3.5 text-primary" />}
                      </button>

                      <div className="my-1 h-px bg-border" />

                      <div className="max-h-60 overflow-y-auto scrollbar-thin">
                        {branches.map((b) => {
                          const selected = b.id === activeBranch;
                          return (
                            <button
                              key={b.id}
                              type="button"
                              role="option"
                              aria-selected={selected}
                              onClick={() => handleSelectBranch(b.id)}
                              className={cn(
                                'flex w-full cursor-pointer items-center justify-between gap-2 rounded-lg px-2.5 py-2 text-left text-xs transition-colors',
                                selected ? 'bg-accent font-semibold text-primary' : 'hover:bg-muted/70'
                              )}
                            >
                              <div className="min-w-0 flex-1">
                                <div className="flex items-center gap-2">
                                  <span className="rounded bg-secondary px-1.5 py-0.5 font-mono text-[10px] font-bold text-secondary-foreground">
                                    {b.code}
                                  </span>
                                  <span className="truncate font-medium text-foreground">{b.name_en}</span>
                                </div>
                                {b.name_km && (
                                  <div className="mt-0.5 truncate pl-9 text-[11px] text-muted-foreground khmer-safe">
                                    {b.name_km}
                                  </div>
                                )}
                              </div>
                              {selected && <Check className="size-3.5 shrink-0 text-primary" />}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Bilingual Locale Switcher (EN / ខ្មែរ) */}
              <div role="group" aria-label="Interface language" className={cn(CONTROL, 'hidden items-center gap-0.5 p-1 sm:flex')}>
                {(['en', 'km'] as const).map((l) => (
                  <button
                    key={l}
                    type="button"
                    aria-pressed={locale === l}
                    onClick={() => router.replace(pathname, { locale: l })}
                    className={cn(
                      'h-8 cursor-pointer rounded-full px-3 text-xs font-medium transition-colors',
                      locale === l
                        ? 'bg-primary text-primary-foreground shadow-sm'
                        : 'text-muted-foreground hover:bg-accent hover:text-foreground'
                    )}
                  >
                    {l === 'en' ? 'EN' : <span lang="km">ខ្មែរ</span>}
                  </button>
                ))}
              </div>

              {/* Interactive Notifications & Operational Alerts Popover */}
              <div className="relative" ref={notifRef}>
                <Tooltip content={t('nav.notifications')} side="bottom">
                  <button
                    type="button"
                    onClick={() => setNotifOpen((v) => !v)}
                    aria-label={t('nav.notifications')}
                    aria-expanded={notifOpen}
                    className={cn(
                      CONTROL,
                      'relative grid size-10 shrink-0 cursor-pointer place-items-center text-muted-foreground transition-colors hover:bg-accent hover:text-foreground'
                    )}
                  >
                    <Bell className="size-4" />
                    {totalBadgeCount > 0 && (
                      <span className="absolute -top-0.5 -right-0.5 grid size-4 place-items-center rounded-full bg-danger text-[9px] font-bold text-white">
                        {totalBadgeCount > 9 ? '9+' : totalBadgeCount}
                      </span>
                    )}
                  </button>
                </Tooltip>

                {notifOpen && (
                  <div className="absolute right-0 z-50 mt-2 w-80 overflow-hidden rounded-xl border border-border bg-popover text-popover-foreground shadow-xl sm:w-96">
                    <div className="flex items-center justify-between border-b border-border px-3.5 py-2.5">
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-semibold text-foreground">{t('nav.notifications')}</span>
                        {totalBadgeCount > 0 && (
                          <span className="rounded-full bg-danger-soft px-2 py-0.5 text-[10px] font-bold text-danger tabular">
                            {totalBadgeCount}
                          </span>
                        )}
                      </div>
                      {unreadNotifs.length > 0 && (
                        <button
                          type="button"
                          onClick={markAllNotificationsRead}
                          className="inline-flex cursor-pointer items-center gap-1 text-[11px] font-medium text-primary hover:underline"
                        >
                          <CheckCheck className="size-3.5" />
                          <span>Mark read</span>
                        </button>
                      )}
                    </div>

                    <div className="max-h-80 divide-y divide-border overflow-y-auto scrollbar-thin">
                      {pendingApprovals > 0 && (
                        <Link
                          href="/approvals"
                          onClick={() => setNotifOpen(false)}
                          className="flex items-start gap-2.5 px-3.5 py-2.5 text-xs transition-colors hover:bg-muted/50"
                        >
                          <span className="mt-1 size-2 shrink-0 rounded-full bg-warning" />
                          <div className="min-w-0 flex-1">
                            <div className="font-semibold text-foreground">
                              {pendingApprovals} Pending Workflow Approvals
                            </div>
                            <div className="text-[11px] text-muted-foreground">
                              Documents awaiting manager review & sign-off
                            </div>
                          </div>
                        </Link>
                      )}

                      {lowStockAlerts.slice(0, 4).map((item) => (
                        <Link
                          key={item.sku}
                          href="/inventory"
                          onClick={() => setNotifOpen(false)}
                          className="flex items-start gap-2.5 px-3.5 py-2.5 text-xs transition-colors hover:bg-muted/50"
                        >
                          <span className="mt-1 size-2 shrink-0 rounded-full bg-danger" />
                          <div className="min-w-0 flex-1">
                            <div className="truncate font-medium text-foreground">
                              Low Stock: {item.sku} — {item.name_en}
                            </div>
                            <div className="text-[11px] text-muted-foreground tabular">
                              Available qty: {Number(item.available).toFixed(0)} units
                            </div>
                          </div>
                        </Link>
                      ))}

                      {notifications.slice(0, 5).map((n) => (
                        <Link
                          key={n.id}
                          href="/notifications"
                          onClick={() => setNotifOpen(false)}
                          className="flex items-start gap-2.5 px-3.5 py-2.5 text-xs transition-colors hover:bg-muted/50"
                        >
                          <span
                            className={cn(
                              'mt-1 size-2 shrink-0 rounded-full',
                              n.is_read ? 'bg-muted-foreground/35' : 'bg-info'
                            )}
                          />
                          <div className="min-w-0 flex-1">
                            <div className={cn('truncate', !n.is_read ? 'font-semibold text-foreground' : 'text-muted-foreground')}>
                              {n.title || 'System Notification'}
                            </div>
                            {(n.body || n.message) && (
                              <div className="line-clamp-2 text-[11px] text-muted-foreground">
                                {n.body || n.message}
                              </div>
                            )}
                          </div>
                        </Link>
                      ))}

                      {pendingApprovals === 0 && lowStockAlerts.length === 0 && notifications.length === 0 && (
                        <div className="px-4 py-8 text-center text-xs text-muted-foreground">
                          All clear — no unread alerts or stock warnings.
                        </div>
                      )}
                    </div>

                    <div className="border-t border-border bg-muted/30 p-2 text-center">
                      <Link
                        href="/notifications"
                        onClick={() => setNotifOpen(false)}
                        className="block rounded-md py-1 text-xs font-semibold text-primary hover:bg-accent"
                      >
                        View all notifications & alerts →
                      </Link>
                    </div>
                  </div>
                )}
              </div>

              {/* User Profile & Display Preferences Menu */}
              {user && (
                <div className="relative" ref={menuRef}>
                  <button
                    type="button"
                    onClick={() => setUserMenuOpen((o) => !o)}
                    aria-label="User profile and display preferences"
                    aria-expanded={userMenuOpen}
                    className={cn(
                      CONTROL,
                      'flex shrink-0 cursor-pointer items-center gap-2 pl-1 transition-colors hover:bg-accent/60 xl:pr-3'
                    )}
                  >
                    <span className="relative grid size-8 shrink-0 place-items-center rounded-full bg-gradient-to-br from-primary to-primary/70 text-xs font-semibold text-primary-foreground">
                      {initials}
                      <span
                        aria-hidden
                        className="absolute -right-0.5 -bottom-0.5 size-2.5 rounded-full bg-success ring-2 ring-card"
                      />
                    </span>
                    <span className="hidden max-w-36 min-w-0 text-left leading-tight xl:block">
                      <span className="block truncate text-xs font-semibold text-foreground">{displayName}</span>
                      <span className="block truncate text-[10.5px] text-muted-foreground">@{user.username}</span>
                    </span>
                    <ChevronDown className="hidden size-3.5 text-muted-foreground xl:block" />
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
                                  theme === m
                                    ? 'bg-card text-foreground shadow-sm ring-1 ring-border'
                                    : 'text-muted-foreground'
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
                                  textSize === sz
                                    ? 'bg-card text-foreground shadow-sm ring-1 ring-border'
                                    : 'text-muted-foreground'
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
                      <div className="space-y-0.5 p-1.5">
                        {canAccessModule(user, ['iam', 'auth']) && (
                          <Link
                            href="/admin/roles"
                            onClick={() => setUserMenuOpen(false)}
                            className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-xs font-medium text-foreground hover:bg-accent"
                          >
                            <ShieldCheck className="size-4 text-primary" />
                            <span>{locale === 'km' ? 'តារាងសិទ្ធិ RBAC (២២ តួនាទី)' : 'Roles & RBAC Matrix'}</span>
                          </Link>
                        )}
                        <Link
                          href="/account/security"
                          onClick={() => setUserMenuOpen(false)}
                          className="flex w-full items-center gap-2 rounded-md px-2.5 py-2 text-xs font-medium text-foreground hover:bg-accent"
                        >
                          <Lock className="size-4 text-primary" />
                          <span>{t('nav.security')}</span>
                        </Link>
                        <button
                          type="button"
                          onClick={handleLogout}
                          className="flex w-full cursor-pointer items-center gap-2 rounded-md px-2.5 py-2 text-xs font-medium text-danger hover:bg-danger-soft/50"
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

      {/* Ctrl+K Global Command Palette Modal */}
      <Modal
        open={paletteOpen}
        onClose={() => setPaletteOpen(false)}
        title={locale === 'km' ? 'ស្វែងរកម៉ូឌុល និងឯកសាររហ័ស' : 'Command Palette & Document Jump'}
        description={
          locale === 'km'
            ? 'ស្វែងរកអេក្រង់ទាំង ១០៣ ឬវាយលេខកូដឯកសារ (INV-, SO-, PO-, PR-, JE-, EMP-)'
            : 'Jump to any of the 103 SRS screens or type a document prefix (INV-, SO-, PO-, PR-, JE-, EMP-)'
        }
        size="md"
      >
        <div className="space-y-3">
          <div className="relative">
            <Search className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-muted-foreground" />
            <input
              autoFocus
              value={paletteQuery}
              onChange={(e) => setPaletteQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') {
                  if (docJumpHit) {
                    setPaletteOpen(false);
                    router.push(docJumpHit.href);
                  } else if (paletteHits[0]) {
                    setPaletteOpen(false);
                    router.push(paletteHits[0].href);
                  }
                }
              }}
              placeholder={
                locale === 'km'
                  ? 'ស្វែងរកម៉ូឌុល លេខកូដ UI ឬលេខឯកសារ (INV-2026-0001)...'
                  : 'Search modules, SRS IDs (e.g. UI-SAL-01), or document numbers (INV-2026-0001)...'
              }
              className="flex h-10 w-full rounded-xl border border-input bg-background pl-10 pr-4 text-sm text-foreground outline-none focus:border-ring focus:ring-2 focus:ring-ring/20"
            />
          </div>

          {docJumpHit && (
            <button
              type="button"
              onClick={() => {
                setPaletteOpen(false);
                router.push(docJumpHit.href);
              }}
              className="flex w-full cursor-pointer items-center justify-between rounded-xl border border-primary/30 bg-accent/60 px-3.5 py-2.5 text-left text-xs transition-colors hover:bg-accent"
            >
              <div>
                <div className="font-semibold text-primary">
                  {locale === 'km' ? docJumpHit.labelKm : `Jump to ${docJumpHit.label}`} &mdash; &ldquo;{paletteQuery.trim()}&rdquo;
                </div>
                <div className="font-mono text-[11px] text-muted-foreground">{docJumpHit.href}</div>
              </div>
              <kbd className="rounded border bg-card px-2 py-0.5 font-mono text-[10px] text-muted-foreground">
                Enter ↵
              </kbd>
            </button>
          )}

          <div className="max-h-72 space-y-1 overflow-y-auto pr-1 scrollbar-thin">
            {paletteHits.length === 0 ? (
              <p className="py-8 text-center text-xs text-muted-foreground">No matching screens found.</p>
            ) : (
              paletteHits.map((hit) => {
                const HitIcon = hit.icon;
                return (
                  <button
                    key={hit.href}
                    type="button"
                    onClick={() => {
                      setPaletteOpen(false);
                      router.push(hit.href);
                    }}
                    className="flex w-full cursor-pointer items-center gap-3 rounded-lg px-3 py-2 text-left text-xs transition-colors hover:bg-accent"
                  >
                    <span className="grid size-7 shrink-0 place-items-center rounded-md bg-muted text-primary">
                      <HitIcon className="size-3.5" />
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="truncate font-medium text-foreground">{hit.label}</div>
                      <div className="truncate text-[11px] text-muted-foreground">{hit.section}</div>
                    </div>
                    <span className="font-mono text-[11px] text-muted-foreground">{hit.href}</span>
                  </button>
                );
              })
            )}
          </div>
        </div>
      </Modal>
    </div>
  );
}
