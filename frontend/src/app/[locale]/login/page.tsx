'use client';

import { zodResolver } from '@hookform/resolvers/zod';
import { Languages, ShieldCheck } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { z } from 'zod';
import { usePathname, useRouter } from '@/i18n/routing';
import { apiFetch, AuthUserSession, saveAuthSession } from '@/lib/api';

const loginSchema = z.object({
  username_or_email: z.string().min(1, 'Username or email is required'),
  password: z.string().min(1, 'Password is required'),
  totp_code: z.string().optional(),
});

type LoginForm = z.infer<typeof loginSchema>;

export default function LoginPage() {
  const t = useTranslations('auth');
  const locale = useLocale();
  const pathname = usePathname();
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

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
      setError(err instanceof Error ? err.message : 'Login failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-950 px-4">
      <div className="w-full max-w-md rounded-xl border border-slate-800 bg-slate-900 p-8 text-slate-100 shadow-2xl">
        <div className="mb-6 flex items-center justify-between">
          <div className="flex items-center gap-2 text-sky-400">
            <ShieldCheck className="h-6 w-6" />
            <span className="text-sm font-bold tracking-wide">ICT BMC SME-ERP</span>
          </div>
          <button
            type="button"
            onClick={() => router.replace(pathname, { locale: locale === 'en' ? 'km' : 'en' })}
            className="flex items-center gap-1 rounded border border-slate-700 px-2.5 py-1 text-xs hover:bg-slate-800"
          >
            <Languages className="h-3.5 w-3.5" />
            <span>{locale === 'en' ? 'ភាសាខ្មែរ' : 'English'}</span>
          </button>
        </div>

        <h1 className="text-xl font-bold">{t('title')}</h1>
        <p className="mt-1 text-xs text-slate-400">{t('subtitle')}</p>

        {error && (
          <div className="mt-4 rounded-md border border-red-800 bg-red-950/60 px-3 py-2 text-xs text-red-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} className="mt-6 space-y-4">
          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">{t('username')}</label>
            <input
              {...register('username_or_email')}
              className="w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-sm outline-none focus:border-sky-500"
              placeholder="admin"
            />
            {errors.username_or_email && (
              <p className="mt-1 text-xs text-red-400">{errors.username_or_email.message}</p>
            )}
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">{t('password')}</label>
            <input
              type="password"
              {...register('password')}
              className="w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-sm outline-none focus:border-sky-500"
              placeholder="••••••••"
            />
            {errors.password && <p className="mt-1 text-xs text-red-400">{errors.password.message}</p>}
          </div>

          <div>
            <label className="mb-1 block text-xs font-medium text-slate-300">{t('totp')}</label>
            <input
              {...register('totp_code')}
              className="w-full rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-sm outline-none focus:border-sky-500"
              placeholder="123456"
            />
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-md bg-sky-600 py-2.5 text-sm font-semibold text-white hover:bg-sky-500 disabled:opacity-60"
          >
            {loading ? '...' : t('submit')}
          </button>
        </form>

        <div className="mt-5 rounded-md border border-slate-800 bg-slate-950/70 p-3 text-[11px] text-slate-400">
          <p>{t('demoHint')}</p>
          <div className="mt-2 flex gap-2">
            <button
              type="button"
              onClick={() => {
                setValue('username_or_email', 'admin');
                setValue('password', 'Admin@2026!');
              }}
              className="rounded bg-slate-800 px-2 py-1 text-[10px] text-sky-300 hover:bg-slate-700"
            >
              Fill Admin
            </button>
            <button
              type="button"
              onClick={() => {
                setValue('username_or_email', 'finance');
                setValue('password', 'Finance@2026!');
              }}
              className="rounded bg-slate-800 px-2 py-1 text-[10px] text-emerald-300 hover:bg-slate-700"
            >
              Fill Finance
            </button>
            <button
              type="button"
              onClick={() => {
                setValue('username_or_email', 'cashier');
                setValue('password', 'Cashier@2026!');
              }}
              className="rounded bg-slate-800 px-2 py-1 text-[10px] text-amber-300 hover:bg-slate-700"
            >
              Fill Cashier
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
