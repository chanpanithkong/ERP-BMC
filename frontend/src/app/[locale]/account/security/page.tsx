'use client';

import { useMutation } from '@tanstack/react-query';
import { KeyRound, Lock, ShieldCheck } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { useState } from 'react';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, Input, PageHeader } from '@/components/ui/primitives';
import { apiFetch, getStoredUser } from '@/lib/api';

export default function AccountSecurityPage() {
  const t = useTranslations('pages.security');
  const user = getStoredUser();

  const [provisioningUri, setProvisioningUri] = useState('');
  const [backupCodes, setBackupCodes] = useState<string[]>([]);
  const [totpCode, setTotpCode] = useState('');
  const [mfaMsg, setMfaMsg] = useState('');
  const [mfaErr, setMfaErr] = useState('');

  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [pwMsg, setPwMsg] = useState('');
  const [pwErr, setPwErr] = useState('');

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
      setMfaMsg('TOTP MFA is now enabled.');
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
      setPwMsg('Password updated successfully.');
      setCurrentPassword('');
      setNewPassword('');
    },
    onError: (e: Error) => {
      setPwMsg('');
      setPwErr(e.message);
    },
  });

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader icon={Lock} title={t('title')} description={t('desc')} />

        {user?.mfa_enrollment_required && !user.mfa_enabled && (
          <Alert tone="warning" title="MFA Policy Notice">
            Your role ({user.roles.join(', ')}) requires TOTP Multi-Factor Authentication under SRS v1.0 Section 16.
          </Alert>
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <ShieldCheck className="size-4 text-primary" />
                TOTP Two-Factor Authentication
              </CardTitle>
              <Badge tone={user?.mfa_enabled ? 'success' : 'warning'}>{user?.mfa_enabled ? 'ENABLED' : 'NOT ENABLED'}</Badge>
            </CardHeader>
            <CardContent className="space-y-4">
              {mfaErr && <Alert tone="danger">{mfaErr}</Alert>}
              {mfaMsg && <Alert tone="success">{mfaMsg}</Alert>}
              <Button onClick={() => enrollMfa.mutate()} disabled={enrollMfa.isPending}>
                Generate TOTP Secret & Backup Codes
              </Button>
              {provisioningUri && (
                <div className="space-y-3 rounded-lg border bg-muted/40 p-3 text-xs">
                  <p className="font-medium">Provisioning URI (add to Authenticator App):</p>
                  <p className="break-all font-mono text-[11px]">{provisioningUri}</p>
                  <p className="font-medium">Backup Codes:</p>
                  <div className="grid grid-cols-4 gap-1 font-mono text-[11px]">
                    {backupCodes.map((c) => (
                      <span key={c} className="rounded border bg-card px-1.5 py-0.5 text-center">{c}</span>
                    ))}
                  </div>
                  <div className="flex gap-2 pt-1">
                    <Input value={totpCode} onChange={(e) => setTotpCode(e.target.value)} placeholder="Enter 6-digit TOTP code" />
                    <Button onClick={() => verifyMfa.mutate()} disabled={!totpCode || verifyMfa.isPending}>Verify</Button>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <KeyRound className="size-4 text-primary" />
                Change Password (Min 12 chars, Last-5 History)
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {pwErr && <Alert tone="danger">{pwErr}</Alert>}
              {pwMsg && <Alert tone="success">{pwMsg}</Alert>}
              <Input type="password" value={currentPassword} onChange={(e) => setCurrentPassword(e.target.value)} placeholder="Current password" />
              <Input type="password" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} placeholder="New password (12+ chars, upper/lower/digit/symbol)" />
              <Button onClick={() => changePw.mutate()} disabled={!currentPassword || !newPassword || changePw.isPending}>
                Update Password
              </Button>
            </CardContent>
          </Card>
        </div>
      </div>
    </ErpShell>
  );
}
