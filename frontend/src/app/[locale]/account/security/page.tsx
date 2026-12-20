'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { History, KeyRound, Laptop, Lock, ShieldCheck, Trash2 } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useEffect, useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, PageHeader } from '@/components/ui/primitives';
import { apiFetch, AuthUserSession, getStoredUser } from '@/lib/api';

interface SessionRow {
  id: string;
  ip_address: string;
  user_agent: string;
  created_at: string;
  expires_at: string;
  revoked_at: string | null;
  is_current: boolean;
}

interface LoginHistoryRow {
  id: string;
  action: string;
  ip_address: string;
  user_agent: string;
  created_at: string;
}

export default function AccountSecurityPage() {
  const t = useTranslations('pages.security');
  const locale = useLocale();
  const isKm = locale === 'km';
  const qc = useQueryClient();
  const [user, setUser] = useState<AuthUserSession | null>(null);

  useEffect(() => {
    setUser(getStoredUser());
  }, []);

  const [provisioningUri, setProvisioningUri] = useState('');
  const [backupCodes, setBackupCodes] = useState<string[]>([]);
  const [totpCode, setTotpCode] = useState('');
  const [mfaMsg, setMfaMsg] = useState('');
  const [mfaErr, setMfaErr] = useState('');

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [pwMsg, setPwMsg] = useState('');
  const [pwErr, setPwErr] = useState('');

  const sessionsQuery = useQuery({
    queryKey: ['auth-my-sessions'],
    queryFn: () => apiFetch<SessionRow[]>('/auth/sessions'),
  });

  const historyQuery = useQuery({
    queryKey: ['auth-login-history'],
    queryFn: () => apiFetch<LoginHistoryRow[]>('/auth/login-history'),
  });

  const enrollMfa = useMutation({
    mutationFn: () => apiFetch<{ provisioning_uri: string; backup_codes: string[] }>('/auth/mfa/enroll', { method: 'POST' }),
    onSuccess: (res) => {
      setMfaErr('');
      setProvisioningUri(res.provisioning_uri);
      setBackupCodes(res.backup_codes);
    },
    onError: (e: Error) => setMfaErr(e.message),
  });

  const verifyMfa = useMutation({
    mutationFn: () => apiFetch<{ mfa_enabled: boolean }>('/auth/mfa/verify', { method: 'POST', body: JSON.stringify({ code: totpCode }) }),
    onSuccess: () => {
      setMfaErr('');
      setMfaMsg(isKm ? 'ការផ្ទៀងផ្ទាត់ 2FA ត្រូវបានបើកដំណើរការ។' : 'TOTP MFA is now enabled.');
      setTotpCode('');
    },
    onError: (e: Error) => setMfaErr(e.message),
  });

  const changePw = useMutation({
    mutationFn: () =>
      apiFetch('/auth/password-change', {
        method: 'POST',
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      }),
    onSuccess: () => {
      setPwErr('');
      setPwMsg(isKm ? 'ពាក្យសម្ងាត់ត្រូវបានផ្លាស់ប្តូរដោយជោគជ័យ។' : 'Password updated successfully.');
      setCurrentPassword('');
      setNewPassword('');
      qc.invalidateQueries({ queryKey: ['auth-login-history'] });
    },
    onError: (e: Error) => {
      setPwMsg('');
      setPwErr(e.message);
    },
  });

  const revokeSession = useMutation({
    mutationFn: (id: string) => apiFetch(`/auth/sessions/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['auth-my-sessions'] });
    },
  });

  const historyCols: ColumnDef<LoginHistoryRow>[] = [
    {
      accessorKey: 'created_at',
      header: isKm ? 'កាលបរិច្ឆេទ' : 'Timestamp',
      cell: ({ row }) => <span className="font-mono text-xs tabular">{row.original.created_at.slice(0, 19).replace('T', ' ')}</span>,
    },
    {
      accessorKey: 'action',
      header: isKm ? 'ព្រឹត្តិការណ៍' : 'Event',
      cell: ({ row }) => (
        <Badge tone={row.original.action === 'LOGIN_FAILED' ? 'danger' : row.original.action === 'PASSWORD_CHANGED' ? 'warning' : 'success'} dot>
          {row.original.action}
        </Badge>
      ),
    },
    { accessorKey: 'ip_address', header: isKm ? 'អាសយដ្ឋាន IP' : 'IP Address', cell: ({ row }) => <span className="font-mono">{row.original.ip_address}</span> },
    {
      accessorKey: 'user_agent',
      header: isKm ? 'ឧបករណ៍ / កម្មវិធី' : 'Device / Browser',
      cell: ({ row }) => <span className="line-clamp-1 max-w-xs text-muted-foreground">{row.original.user_agent}</span>,
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader icon={Lock} title={t('title')} description={t('desc')} />

        {user?.mfa_enrollment_required && !user.mfa_enabled && (
          <Alert tone="warning" title={isKm ? 'សេចក្តីជូនដំណឹងអំពី MFA' : 'MFA Policy Notice'}>
            {isKm
              ? `តួនាទីរបស់អ្នក (${user.roles.join(', ')}) តម្រូវឱ្យបើក TOTP 2FA តាម SRS v1.0 ផ្នែកទី ១៦។`
              : `Your role (${user.roles.join(', ')}) requires TOTP Multi-Factor Authentication under SRS v1.0 Section 16.`}
          </Alert>
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 khmer-safe">
                <ShieldCheck className="size-4 text-primary" />
                {isKm ? 'ការផ្ទៀងផ្ទាត់ 2 ជំហាន (TOTP 2FA)' : 'TOTP Two-Factor Authentication'}
              </CardTitle>
              <Badge tone={user?.mfa_enabled ? 'success' : 'warning'} dot>
                {user?.mfa_enabled ? (isKm ? 'បានបើក' : 'ENABLED') : isKm ? 'មិនទាន់បើក' : 'NOT ENABLED'}
              </Badge>
            </CardHeader>
            <CardContent className="space-y-4">
              {mfaErr && <Alert tone="danger">{mfaErr}</Alert>}
              {mfaMsg && <Alert tone="success">{mfaMsg}</Alert>}
              <Button onClick={() => enrollMfa.mutate()} disabled={enrollMfa.isPending}>
                {isKm ? 'បង្កើតកូដសម្ងាត់ TOTP និងកូដបម្រុង' : 'Generate TOTP Secret & Backup Codes'}
              </Button>
              {provisioningUri && (
                <div className="space-y-3 rounded-lg border bg-muted/40 p-3 text-xs">
                  <p className="font-medium khmer-safe">
                    {isKm ? 'តំណភ្ជាប់កម្មវិធី Authenticator:' : 'Provisioning URI (add to Authenticator App):'}
                  </p>
                  <p className="break-all font-mono text-[11px]">{provisioningUri}</p>
                  <p className="font-medium khmer-safe">{isKm ? 'កូដបម្រុង (Backup Codes):' : 'Backup Codes:'}</p>
                  <div className="grid grid-cols-4 gap-1 font-mono text-[11px]">
                    {backupCodes.map((c) => (
                      <span key={c} className="rounded border bg-card px-1.5 py-0.5 text-center">
                        {c}
                      </span>
                    ))}
                  </div>
                  <div className="flex gap-2 pt-1">
                    <Input
                      value={totpCode}
                      onChange={(e) => setTotpCode(e.target.value)}
                      placeholder={isKm ? 'បញ្ចូលកូដ TOTP ៦ ខ្ទង់' : 'Enter 6-digit TOTP code'}
                    />
                    <Button onClick={() => verifyMfa.mutate()} disabled={!totpCode || verifyMfa.isPending}>
                      {isKm ? 'ផ្ទៀងផ្ទាត់' : 'Verify'}
                    </Button>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 khmer-safe">
                <KeyRound className="size-4 text-primary" />
                {isKm ? 'ផ្លាស់ប្តូរពាក្យសម្ងាត់ (យ៉ាងតិច ១២ តួអក្សរ)' : 'Change Password (Min 12 chars, Last-5 History)'}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {pwErr && <Alert tone="danger">{pwErr}</Alert>}
              {pwMsg && <Alert tone="success">{pwMsg}</Alert>}
              <Input
                type="password"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
                placeholder={isKm ? 'ពាក្យសម្ងាត់បច្ចុប្បន្ន' : 'Current password'}
              />
              <Input
                type="password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder={
                  isKm
                    ? 'ពាក្យសម្ងាត់ថ្មី (១២+ តួអក្សរ អក្សរធំ/តូច លេខ និងនិមិត្តសញ្ញា)'
                    : 'New password (12+ chars, upper/lower/digit/symbol)'
                }
              />
              <Button onClick={() => changePw.mutate()} disabled={!currentPassword || !newPassword || changePw.isPending}>
                {isKm ? 'រក្សាទុកពាក្យសម្ងាត់ថ្មី' : 'Update Password'}
              </Button>
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 khmer-safe">
              <Laptop className="size-4 text-primary" />
              {isKm ? 'សម័យចូលប្រើប្រាស់សកម្ម (Active Sessions · FR-017)' : 'Active & Recent Refresh Sessions (FR-017)'}
            </CardTitle>
            <Badge tone="info" dot>
              {(sessionsQuery.data ?? []).filter((s) => !s.revoked_at).length} {isKm ? 'សកម្ម' : 'active'}
            </Badge>
          </CardHeader>
          <CardContent className="space-y-2">
            {(sessionsQuery.data ?? []).length === 0 ? (
              <p className="text-xs text-muted-foreground">{isKm ? 'មិនមានសម័យចូលប្រើទេ។' : 'No refresh sessions recorded.'}</p>
            ) : (
              (sessionsQuery.data ?? []).map((s) => (
                <div key={s.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border px-3.5 py-2.5 text-xs">
                  <div className="min-w-0 flex-1 space-y-0.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono font-semibold text-foreground">{s.ip_address}</span>
                      {s.is_current && <Badge tone="primary">{isKm ? 'បច្ចុប្បន្ន' : 'CURRENT'}</Badge>}
                      <Badge tone={s.revoked_at ? 'outline' : 'success'} dot>
                        {s.revoked_at ? (isKm ? 'បានដកហូត' : 'REVOKED') : isKm ? 'សកម្ម' : 'ACTIVE'}
                      </Badge>
                    </div>
                    <p className="truncate text-[11px] text-muted-foreground">{s.user_agent}</p>
                    <p className="font-mono text-[10.5px] text-muted-foreground tabular">
                      {isKm ? 'បង្កើត៖' : 'Created:'} {s.created_at.slice(0, 19).replace('T', ' ')} ·{' '}
                      {isKm ? 'ផុតកំណត់៖' : 'Expires:'} {s.expires_at.slice(0, 10)}
                    </p>
                  </div>
                  {!s.revoked_at && (
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={revokeSession.isPending}
                      onClick={() => revokeSession.mutate(s.id)}
                    >
                      <Trash2 className="size-3.5 text-danger" />
                      {isKm ? 'ដកហូតសម័យ' : 'Revoke'}
                    </Button>
                  )}
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <div className="space-y-2">
          <h2 className="flex items-center gap-2 text-sm font-semibold khmer-safe">
            <History className="size-4 text-primary" />
            {isKm ? 'ប្រវត្តិការចូលប្រើប្រាស់គណនី (Audit Trail)' : 'Recent Login & Security Activity'}
          </h2>
          <DataTable
            columns={historyCols}
            data={historyQuery.data ?? []}
            searchPlaceholder={isKm ? 'ស្វែងរក IP ឬព្រឹត្តិការណ៍...' : 'Filter IP or event...'}
          />
        </div>
      </div>
    </ErpShell>
  );
}
