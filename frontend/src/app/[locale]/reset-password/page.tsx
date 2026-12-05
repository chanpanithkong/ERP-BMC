'use client';

import { KeyRound } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { Alert, Button, Card, Input } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch } from '@/lib/api';

export default function ResetPasswordPage() {
  const locale = useLocale();
  const [email, setEmail] = useState('');
  const [token, setToken] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const requestReset = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setErr('');
      const res = await apiFetch<{ message: string }>('/auth/password-forgot', {
        method: 'POST',
        body: JSON.stringify({ email }),
      });
      setMsg(res.message);
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : String(ex));
    }
  };

  const confirmReset = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      setErr('');
      await apiFetch('/auth/password-reset', {
        method: 'POST',
        body: JSON.stringify({ token, new_password: newPassword }),
      });
      setMsg(locale === 'km' ? 'បានផ្លាស់ប្តូរពាក្យសម្ងាត់ដោយជោគជ័យ។' : 'Password reset complete. You may now sign in.');
    } catch (ex) {
      setErr(ex instanceof Error ? ex.message : String(ex));
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-background p-4">
      <Card className="w-full max-w-md space-y-5 p-6">
        <div className="flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-xl bg-primary text-primary-foreground">
            <KeyRound className="size-5" />
          </span>
          <div>
            <h1 className="text-lg font-semibold">
              {locale === 'km' ? 'កំណត់ពាក្យសម្ងាត់ឡើងវិញ' : 'Reset Password (UI-AUT-02)'}
            </h1>
            <p className="text-xs text-muted-foreground">ICT BMC SME-ERP Security</p>
          </div>
        </div>

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <form onSubmit={requestReset} className="space-y-3 border-b pb-4">
          <label className="text-xs font-medium text-muted-foreground">
            {locale === 'km' ? 'អ៊ីមែលគណនី' : 'Step 1 — Account Email'}
          </label>
          <Input type="email" required placeholder="user@ictbmc.com" value={email} onChange={(e) => setEmail(e.target.value)} />
          <Button type="submit" variant="outline" className="w-full">
            {locale === 'km' ? 'ផ្ញើតំណភ្ជាប់កំណត់ឡើងវិញ' : 'Send Reset Token'}
          </Button>
        </form>

        <form onSubmit={confirmReset} className="space-y-3">
          <label className="text-xs font-medium text-muted-foreground">
            {locale === 'km' ? 'កូដផ្ទៀងផ្ទាត់ និងពាក្យសម្ងាត់ថ្មី (>=12 តួអក្សរ)' : 'Step 2 — Reset Token & New Password (>=12 chars)'}
          </label>
          <Input required placeholder="Reset token" value={token} onChange={(e) => setToken(e.target.value)} />
          <Input
            type="password"
            required
            placeholder="New strong password"
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
          />
          <Button type="submit" className="w-full">
            {locale === 'km' ? 'រក្សាទុកពាក្យសម្ងាត់ថ្មី' : 'Reset Password'}
          </Button>
        </form>

        <div className="text-center text-xs">
          <Link href="/login" className="text-primary underline">
            {locale === 'km' ? 'ត្រឡប់ទៅការចូលប្រព័ន្ធ' : 'Back to Login'}
          </Link>
        </div>
      </Card>
    </div>
  );
}
