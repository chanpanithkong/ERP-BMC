'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { Building2, Calculator, Loader2, LockKeyhole, PackageCheck, ScrollText, ShieldCheck } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { Alert, Button, Input } from '@/components/ui/primitives';
import { usePathname, useRouter } from '@/i18n/routing';
import { apiFetch, AuthUserSession, saveAuthSession } from '@/lib/api';

const loginSchema = z.object({
  username_or_email: z.string().min(1, 'Required'),
  password: z.string().min(1, 'Required'),
  totp_code: z.string().optional(),
});

type LoginForm = z.infer<typeof loginSchema>;

export default function LoginPage() {
  const t = useTranslations('auth');
  const tApp = useTranslations('app');
  const locale = useLocale();
  const pathname = usePathname();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const features = [
    { icon: Calculator, title: t('feat1Title'), text: t('feat1Text') },
    { icon: PackageCheck, title: t('feat2Title'), text: t('feat2Text') },
    { icon: ShieldCheck, title: t('feat3Title'), text: t('feat3Text') },
    { icon: ScrollText, title: t('feat4Title'), text: t('feat4Text') },
  ];

  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors },
  } = useForm<LoginForm>({ resolver: zodResolver(loginSchema) });

  const onSubmit = async (data: LoginForm) => {
    setError(null);
    setLoading(true);
    try {
      const resp = await apiFetch<{ access_token: string; user: AuthUserSession }>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({
          username_or_email: data.username_or_email,
          password: data.password,
          totp_code: data.totp_code || undefined,
        }),
      });
      saveAuthSession(resp.access_token, resp.user);
      localStorage.setItem('sme_erp_company_id', resp.user.company_id);
      router.replace('/dashboard');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign-in failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid min-h-screen bg-background lg:grid-cols-[1.1fr_1fr]">
      <aside className="relative hidden overflow-hidden bg-[linear-gradient(150deg,oklch(0.3_0.06_175),oklch(0.22_0.045_195))] p-12 text-white lg:flex lg:flex-col">
        <div aria-hidden className="absolute -top-24 -left-24 size-96 rounded-full bg-[oklch(0.6_0.12_165)] opacity-25 blur-3xl" />
        <div aria-hidden className="absolute -right-20 bottom-0 size-80 rounded-full bg-[oklch(0.75_0.13_80)] opacity-20 blur-3xl" />
        <div
          aria-hidden
          className="absolute inset-0 bg-[radial-gradient(circle_at_1px_1px,rgb(255_255_255/0.06)_1px,transparent_0)] [background-size:22px_22px]"
        />

        <div className="relative flex items-center gap-3">
          <span className="relative grid size-10 place-items-center rounded-xl bg-white/15 ring-1 ring-white/20 backdrop-blur">
            <Building2 className="size-5" />
            <span
              className="absolute -right-0.5 -bottom-0.5 size-3 rounded-full border-2 border-[oklch(0.28_0.055_180)] bg-[oklch(0.78_0.13_80)]"
              aria-hidden
            />
          </span>
          <div>
            <p className="font-semibold tracking-tight">{tApp('name')}</p>
            <p className="text-xs text-white/65">{t('heroBrandSub')}</p>
          </div>
        </div>

        <div className="relative mt-auto max-w-lg">
          <h2 className="text-3xl leading-tight font-semibold tracking-tight">{t('heroTitle')}</h2>
          <ul className="mt-8 grid gap-5">
            {features.map((f) => (
              <li key={f.title} className="flex gap-3">
                <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-white/10 ring-1 ring-white/15">
                  <f.icon className="size-4" />
                </span>
                <span>
                  <span className="block text-sm font-medium">{f.title}</span>
                  <span className="block text-sm text-white/65">{f.text}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>

        <p className="relative mt-12 text-xs text-white/45">{t('heroFooter')}</p>
      </aside>

      <main className="flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-sm">
          <div className="mb-6 flex justify-end gap-1.5 text-xs">
            {(['en', 'km'] as const).map((l) => (
              <button
                key={l}
                type="button"
                onClick={() => router.replace(pathname, { locale: l })}
                aria-pressed={locale === l}
                className={`cursor-pointer rounded-full border px-3 py-1 transition-colors ${
                  locale === l
                    ? 'border-primary bg-primary/10 font-semibold text-primary'
                    : 'text-muted-foreground hover:text-foreground'
                }`}
              >
                {l === 'en' ? 'English' : 'ខ្មែរ'}
              </button>
            ))}
          </div>

          <div className="mb-8 lg:hidden">
            <p className="text-lg font-semibold text-primary">{tApp('name')}</p>
            <p className="text-sm text-muted-foreground">{t('subtitle')}</p>
          </div>

          <h1 className="text-2xl font-semibold tracking-tight">{t('title')}</h1>
          <p className="mt-1 mb-7 text-sm text-muted-foreground">{t('subtitle')}</p>

          {error && (
            <Alert tone="danger" className="mb-4">
              {error}
            </Alert>
          )}

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4" noValidate>
            <div className="grid gap-1.5">
              <label className="text-sm font-medium">{t('username')}</label>
              <Input className="h-10" autoComplete="username" autoFocus {...register('username_or_email')} placeholder="admin" />
              {errors.username_or_email && (
                <p className="text-xs text-destructive">{errors.username_or_email.message}</p>
              )}
            </div>

            <div className="grid gap-1.5">
              <label className="text-sm font-medium">{t('password')}</label>
              <Input
                className="h-10"
                type="password"
                autoComplete="current-password"
                {...register('password')}
                placeholder="••••••••"
              />
              {errors.password && <p className="text-xs text-destructive">{errors.password.message}</p>}
            </div>

            <div className="grid gap-1.5">
              <label className="text-sm font-medium">{t('totp')}</label>
              <Input className="h-10 font-mono" {...register('totp_code')} placeholder="123456" />
            </div>

            <Button type="submit" className="h-10 w-full" disabled={loading}>
              {loading ? <Loader2 className="animate-spin" /> : <LockKeyhole />}
              <span>{t('submit')}</span>
            </Button>
          </form>

          <div className="mt-6 rounded-xl border bg-muted/40 p-3.5 text-xs">
            <p className="font-medium text-foreground">{t('quickDemo')}</p>
            <p className="mt-0.5 text-[11px] text-muted-foreground">{t('demoHint')}</p>
            <div className="mt-2.5 flex flex-wrap gap-1.5">
              {[
                { label: 'Admin', u: 'admin', p: 'Admin@2026!' },
                { label: 'Finance', u: 'finance', p: 'Finance@2026!' },
                { label: 'Accountant', u: 'accountant', p: 'Acct@2026!' },
                { label: 'Cashier', u: 'cashier', p: 'Cashier@2026!' },
                { label: 'Payroll', u: 'payroll', p: 'Payroll@2026!' },
              ].map((acc) => (
                <button
                  key={acc.u}
                  type="button"
                  onClick={() => {
                    setValue('username_or_email', acc.u);
                    setValue('password', acc.p);
                  }}
                  className="cursor-pointer rounded-md border bg-card px-2.5 py-1 text-[11px] font-medium text-foreground hover:border-primary/40 hover:bg-accent"
                >
                  {acc.label}
                </button>
              ))}
            </div>
          </div>

          <p className="mt-6 border-t pt-4 text-xs text-muted-foreground">{t('auditNotice')}</p>
        </div>
      </main>
    </div>
  );
}
