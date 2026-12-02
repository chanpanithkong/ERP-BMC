'use client';

import {
  Bell,
  BookOpen,
  Building2,
  Calculator,
  CheckSquare,
  ChevronLeft,
  ChevronRight,
  Cpu,
  FileBarChart2,
  Languages,
  LayoutDashboard,
  LogOut,
  Moon,
  Package,
  Receipt,
  Search,
  Settings,
  ShoppingBag,
  ShoppingCart,
  Store,
  Sun,
  Users,
  Wallet,
} from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useEffect, useState } from 'react';
import { useTheme } from '@/components/Providers';
import { Link, usePathname, useRouter } from '@/i18n/routing';
import { apiFetch, clearAuthSession, getStoredUser } from '@/lib/api';

interface BranchItem {
  id: string;
  code: string;
  name_en: string;
  name_km: string;
}

export function ErpShell({ children }: { children: React.ReactNode }) {
  const t = useTranslations();
  const locale = useLocale();
  const pathname = usePathname();
  const router = useRouter();
  const { dark, toggleDark } = useTheme();
  const [collapsed, setCollapsed] = useState(false);
  const [user, setUser] = useState<ReturnType<typeof getStoredUser>>(null);
  const [branches, setBranches] = useState<BranchItem[]>([]);
  const [activeBranch, setActiveBranch] = useState<string>('');
  const [searchQuery, setSearchQuery] = useState('');

  useEffect(() => {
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
        if (saved) setActiveBranch(saved);
        else if (list[0]) {
          setActiveBranch(list[0].id);
          localStorage.setItem('sme_erp_branch_id', list[0].id);
        }
      })
      .catch(() => {});
  }, [router]);

  const navItems = [
    { href: '/dashboard', label: t('nav.dashboard'), icon: LayoutDashboard },
    { href: '/org', label: t('nav.org'), icon: Building2 },
    { href: '/master-data', label: t('nav.masterData'), icon: BookOpen },
    { href: '/crm', label: t('nav.crm'), icon: Users },
    { href: '/sales', label: t('nav.sales'), icon: ShoppingCart },
    { href: '/purchasing', label: t('nav.purchasing'), icon: ShoppingBag },
    { href: '/pos', label: t('nav.pos'), icon: Store },
    { href: '/inventory', label: t('nav.inventory'), icon: Package },
    { href: '/accounting', label: t('nav.accounting'), icon: Calculator },
    { href: '/hr-payroll', label: t('nav.hrPayroll'), icon: Wallet },
    { href: '/expenses', label: t('nav.expenses'), icon: Receipt },
    { href: '/approvals', label: t('nav.approvals'), icon: CheckSquare },
    { href: '/reports', label: t('nav.reports'), icon: FileBarChart2 },
    { href: '/enterprise', label: t('nav.enterpriseOpt'), icon: Cpu },
    { href: '/admin', label: t('nav.admin'), icon: Settings },
  ].filter((item) => !searchQuery || item.label.toLowerCase().includes(searchQuery.toLowerCase()));

  const switchLocale = () => {
    const nextLocale = locale === 'en' ? 'km' : 'en';
    router.replace(pathname, { locale: nextLocale });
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

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      {/* Sidebar */}
      <aside
        className={`flex flex-col border-r border-border bg-card transition-all duration-200 ${
          collapsed ? 'w-16' : 'w-64'
        }`}
      >
        <div className="flex h-14 items-center justify-between border-b border-border px-3">
          {!collapsed && (
            <div className="flex flex-col">
              <span className="text-sm font-bold text-primary">ICT BMC SME-ERP</span>
              <span className="text-[10px] text-muted-foreground">v1.0 • Cambodia</span>
            </div>
          )}
          <button
            onClick={() => setCollapsed(!collapsed)}
            className="rounded p-1.5 hover:bg-muted"
            aria-label="Toggle sidebar"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto p-2">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex items-center gap-3 rounded-md px-2.5 py-2 text-xs font-medium transition-colors ${
                  active
                    ? 'bg-primary text-primary-foreground'
                    : 'text-foreground/80 hover:bg-muted hover:text-foreground'
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-border p-2">
          <button
            onClick={handleLogout}
            className="flex w-full items-center gap-3 rounded-md px-2.5 py-2 text-xs font-medium text-red-600 hover:bg-red-50 dark:text-red-400 dark:hover:bg-red-950/30"
          >
            <LogOut className="h-4 w-4 shrink-0" />
            {!collapsed && <span>{t('app.logout')}</span>}
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col overflow-hidden">
        <header className="flex h-14 items-center justify-between gap-4 border-b border-border bg-card px-4">
          <div className="flex items-center gap-3">
            <div className="relative hidden md:block">
              <Search className="absolute left-2.5 top-2 h-4 w-4 text-muted-foreground" />
              <input
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder={t('app.searchPlaceholder')}
                className="h-8 w-72 rounded-md border border-border bg-background pl-8 pr-3 text-xs outline-none focus:border-primary"
              />
            </div>

            {branches.length > 0 && (
              <select
                value={activeBranch}
                onChange={(e) => {
                  setActiveBranch(e.target.value);
                  localStorage.setItem('sme_erp_branch_id', e.target.value);
                }}
                className="h-8 rounded-md border border-border bg-background px-2 text-xs"
                aria-label={t('app.branch')}
              >
                {branches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.code} — {locale === 'km' && b.name_km ? b.name_km : b.name_en}
                  </option>
                ))}
              </select>
            )}
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={switchLocale}
              className="flex items-center gap-1.5 rounded-md border border-border px-2.5 py-1.5 text-xs font-medium hover:bg-muted"
            >
              <Languages className="h-3.5 w-3.5" />
              <span>{locale === 'en' ? 'ភាសាខ្មែរ' : 'English'}</span>
            </button>

            <button
              onClick={toggleDark}
              className="rounded-md border border-border p-1.5 hover:bg-muted"
              aria-label="Toggle theme"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            <Link href="/approvals" className="rounded-md border border-border p-1.5 hover:bg-muted" aria-label="Notifications">
              <Bell className="h-4 w-4" />
            </Link>

            {user && (
              <div className="hidden items-center gap-2 border-l border-border pl-3 sm:flex">
                <div className="flex h-7 w-7 items-center justify-center rounded-full bg-primary text-xs font-bold text-primary-foreground">
                  {user.username.slice(0, 2).toUpperCase()}
                </div>
                <div className="flex flex-col text-left">
                  <span className="text-xs font-semibold leading-tight">
                    {locale === 'km' && user.full_name_km ? user.full_name_km : user.full_name_en}
                  </span>
                  <span className="text-[10px] text-muted-foreground">{user.roles.join(', ')}</span>
                </div>
              </div>
            )}
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-4 md:p-6">{children}</main>
      </div>
    </div>
  );
}
