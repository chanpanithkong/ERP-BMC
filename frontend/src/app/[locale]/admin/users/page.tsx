'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { KeyRound, LockOpen, ShieldAlert, ShieldCheck, UserCheck, UserPlus, Users, UserX } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useMemo, useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, Modal, PageHeader } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch } from '@/lib/api';

interface IamUserRow {
  id: string;
  username: string;
  email: string;
  full_name_en: string;
  full_name_km: string;
  phone: string | null;
  assigned_branch_ids: string[];
  roles: string[];
  is_active: boolean;
  is_locked: boolean;
  mfa_enabled: boolean;
  last_login_at: string | null;
  row_version: number;
}

interface IamRoleItem {
  code: string;
  short_code: string;
  scope: string;
}

interface BranchItem {
  id: string;
  code: string;
  name_en: string;
}

function generateStrongPassword(): string {
  const upper = 'ABCDEFGHJKLMNPQRSTUVWXYZ';
  const lower = 'abcdefghijkmnpqrstuvwxyz';
  const digits = '23456789';
  const symbols = '!@#$%^&*';
  const pick = (s: string) => s[Math.floor(Math.random() * s.length)];
  const base = [
    pick(upper),
    pick(upper),
    pick(lower),
    pick(lower),
    pick(lower),
    pick(digits),
    pick(digits),
    pick(symbols),
    pick(upper + lower + digits),
    pick(upper + lower + digits),
    pick(upper + lower + digits),
    pick(symbols + digits),
  ];
  return base.join('');
}

export default function AdminUsersPage() {
  const locale = useLocale();
  const isKm = locale === 'km';
  const qc = useQueryClient();

  const [showCreate, setShowCreate] = useState(false);
  const [editingUser, setEditingUser] = useState<IamUserRow | null>(null);
  const [resetTarget, setResetTarget] = useState<IamUserRow | null>(null);
  const [resetPasswordVal, setResetPasswordVal] = useState('');

  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [fullNameEn, setFullNameEn] = useState('');
  const [fullNameKm, setFullNameKm] = useState('');
  const [phone, setPhone] = useState('');
  const [password, setPassword] = useState('');
  const [selectedRoles, setSelectedRoles] = useState<string[]>(['SALES_OFFICER']);
  const [selectedBranches, setSelectedBranches] = useState<string[]>([]);

  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: users = [], isLoading } = useQuery({
    queryKey: ['iam-users-list'],
    queryFn: () => apiFetch<IamUserRow[]>('/iam/users'),
  });

  const { data: roles = [] } = useQuery({
    queryKey: ['iam-roles-list'],
    queryFn: () => apiFetch<IamRoleItem[]>('/iam/roles'),
  });

  const { data: branches = [] } = useQuery({
    queryKey: ['org-branches-iam'],
    queryFn: () => apiFetch<BranchItem[]>('/org/branches'),
  });

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ['iam-users-list'] });
    qc.invalidateQueries({ queryKey: ['iam-user-roles-list'] });
  };

  const toggleItem = (arr: string[], val: string, setter: (next: string[]) => void) => {
    setter(arr.includes(val) ? arr.filter((x) => x !== val) : [...arr, val]);
  };

  const createUser = useMutation({
    mutationFn: () =>
      apiFetch('/iam/users', {
        method: 'POST',
        body: JSON.stringify({
          username,
          email,
          full_name_en: fullNameEn,
          full_name_km: fullNameKm,
          phone: phone || null,
          password,
          role_codes: selectedRoles,
          assigned_branch_ids: selectedBranches,
        }),
      }),
    onSuccess: () => {
      setErr('');
      setMsg(isKm ? 'បានបង្កើតអ្នកប្រើប្រាស់ និងកំណត់តួនាទីរួចរាល់។' : 'User created and roles assigned.');
      setUsername('');
      setEmail('');
      setFullNameEn('');
      setFullNameKm('');
      setPhone('');
      setPassword('');
      setShowCreate(false);
      refresh();
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const updateUser = useMutation({
    mutationFn: () => {
      if (!editingUser) throw new Error('No user selected');
      return apiFetch(`/iam/users/${editingUser.id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          full_name_en: fullNameEn,
          full_name_km: fullNameKm,
          phone: phone || null,
          is_active: editingUser.is_active,
          role_codes: selectedRoles,
          assigned_branch_ids: selectedBranches,
          row_version: editingUser.row_version,
        }),
      });
    },
    onSuccess: () => {
      setErr('');
      setMsg(isKm ? 'បានធ្វើបច្ចុប្បន្នភាពគណនីអ្នកប្រើប្រាស់។' : 'User profile and roles updated.');
      setEditingUser(null);
      refresh();
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const userAction = useMutation({
    mutationFn: ({ id, action, body }: { id: string; action: string; body?: Record<string, unknown> }) =>
      apiFetch(`/iam/users/${id}/${action}`, {
        method: 'POST',
        body: JSON.stringify(body || {}),
      }),
    onSuccess: (_res, vars) => {
      setErr('');
      setMsg(`Action ${vars.action.toUpperCase()} completed.`);
      setResetTarget(null);
      setResetPasswordVal('');
      refresh();
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const startEdit = (u: IamUserRow) => {
    setShowCreate(false);
    setResetTarget(null);
    setEditingUser(u);
    setFullNameEn(u.full_name_en);
    setFullNameKm(u.full_name_km || '');
    setPhone(u.phone || '');
    setSelectedRoles(u.roles.length ? u.roles : []);
    setSelectedBranches(u.assigned_branch_ids || []);
  };

  const startCreate = () => {
    setEditingUser(null);
    setResetTarget(null);
    setFullNameEn('');
    setFullNameKm('');
    setPhone('');
    setSelectedRoles(['SALES_OFFICER']);
    setSelectedBranches(branches[0] ? [branches[0].id] : []);
    setShowCreate((v) => !v);
  };

  const stats = useMemo(
    () => ({
      total: users.length,
      active: users.filter((u) => u.is_active).length,
      mfa: users.filter((u) => u.mfa_enabled).length,
      locked: users.filter((u) => u.is_locked).length,
    }),
    [users]
  );

  const columns: ColumnDef<IamUserRow>[] = [
    {
      accessorKey: 'username',
      header: isKm ? 'ឈ្មោះគណនី' : 'Username',
      cell: ({ row }) => (
        <div>
          <div className="font-mono font-semibold">{row.original.username}</div>
          <div className="text-xs text-muted-foreground">{row.original.email}</div>
        </div>
      ),
    },
    {
      accessorKey: 'full_name_en',
      header: isKm ? 'ឈ្មោះពេញ' : 'Full Name',
      cell: ({ row }) => (
        <div>
          <div>{isKm && row.original.full_name_km ? row.original.full_name_km : row.original.full_name_en}</div>
          {row.original.phone && <div className="text-xs text-muted-foreground">{row.original.phone}</div>}
        </div>
      ),
    },
    {
      accessorKey: 'roles',
      header: isKm ? 'តួនាទី' : 'Assigned Roles',
      cell: ({ row }) => (
        <div className="flex flex-wrap gap-1">
          {row.original.roles.length === 0 ? (
            <Badge tone="warning">NO ROLE</Badge>
          ) : (
            row.original.roles.map((r) => (
              <Badge key={r} tone={r === 'SUPER_ADMIN' ? 'primary' : 'neutral'}>
                {r}
              </Badge>
            ))
          )}
        </div>
      ),
    },
    {
      accessorKey: 'is_active',
      header: isKm ? 'ស្ថានភាព' : 'Status',
      cell: ({ row }) => (
        <div className="flex flex-wrap gap-1">
          <Badge tone={row.original.is_active ? 'success' : 'danger'}>
            {row.original.is_active ? (isKm ? 'សកម្ម' : 'Active') : isKm ? 'ផ្អាក' : 'Inactive'}
          </Badge>
          {row.original.is_locked && <Badge tone="danger">Locked</Badge>}
          <Badge tone={row.original.mfa_enabled ? 'primary' : 'neutral'}>
            {row.original.mfa_enabled ? '2FA' : 'No 2FA'}
          </Badge>
        </div>
      ),
    },
    {
      id: 'actions',
      header: isKm ? 'សកម្មភាព' : 'Actions',
      cell: ({ row }) => {
        const u = row.original;
        return (
          <div className="flex flex-wrap gap-1.5">
            <Button size="xs" variant="outline" onClick={() => startEdit(u)}>
              {isKm ? 'កែប្រែ' : 'Edit'}
            </Button>
            {u.is_active ? (
              <Button size="xs" variant="outline" onClick={() => userAction.mutate({ id: u.id, action: 'deactivate' })}>
                <UserX className="size-3" />
                {isKm ? 'បិទ' : 'Deactivate'}
              </Button>
            ) : (
              <Button size="xs" variant="success" onClick={() => userAction.mutate({ id: u.id, action: 'activate' })}>
                <UserCheck className="size-3" />
                {isKm ? 'បើក' : 'Activate'}
              </Button>
            )}
            {u.is_locked && (
              <Button size="xs" variant="outline" onClick={() => userAction.mutate({ id: u.id, action: 'unlock' })}>
                <LockOpen className="size-3" />
                Unlock
              </Button>
            )}
            <Button
              size="xs"
              variant="outline"
              onClick={() => {
                setResetTarget(u);
                setResetPasswordVal(generateStrongPassword());
              }}
            >
              <KeyRound className="size-3" />
              {isKm ? 'ប្តូរពាក្យសម្ងាត់' : 'Reset PW'}
            </Button>
            <Button size="xs" variant="outline" onClick={() => userAction.mutate({ id: u.id, action: 'revoke-sessions' })}>
              <ShieldAlert className="size-3" />
              {isKm ? 'ផ្តាច់សម័យ' : 'Revoke'}
            </Button>
          </div>
        );
      },
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={Users}
          title={isKm ? 'ការគ្រប់គ្រងអ្នកប្រើប្រាស់ (IAM)' : 'Users & Access Control (UI-IAM-01)'}
          description={
            isKm
              ? 'បង្កើតអ្នកប្រើប្រាស់ថ្មី កែប្រែព័ត៌មាន កំណត់តួនាទី សាខា និងដោះសោគណនី'
              : 'Create and manage ERP user accounts, password policy (>=12 chars), branch scopes, and 22-role assignments'
          }
          actions={
            <div className="flex flex-wrap gap-2">
              <Link
                href="/admin/user-roles"
                className="inline-flex h-8 items-center gap-1.5 rounded-md border bg-card px-3 text-xs font-medium hover:bg-accent"
              >
                <ShieldCheck className="size-3.5" />
                {isKm ? 'ការផ្គូផ្គងតួនាទី' : 'Role Assignments'}
              </Link>
              <Link
                href="/admin/roles"
                className="inline-flex h-8 items-center gap-1.5 rounded-md border bg-card px-3 text-xs font-medium hover:bg-accent"
              >
                {isKm ? 'តារាងសិទ្ធិ RBAC' : 'RBAC Matrix'}
              </Link>
              <Button size="sm" onClick={startCreate}>
                <UserPlus className="size-3.5" />
                {isKm ? 'បង្កើតអ្នកប្រើប្រាស់' : 'New User'}
              </Button>
            </div>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <div className="grid gap-3 sm:grid-cols-4">
          <Card className="p-4">
            <div className="text-xs text-muted-foreground">{isKm ? 'អ្នកប្រើប្រាស់សរុប' : 'Total Users'}</div>
            <div className="mt-1 text-2xl font-semibold tabular">{stats.total}</div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-muted-foreground">{isKm ? 'សកម្ម' : 'Active'}</div>
            <div className="mt-1 text-2xl font-semibold text-emerald-600 tabular">{stats.active}</div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-muted-foreground">{isKm ? 'បានបើក 2FA MFA' : 'MFA Enabled'}</div>
            <div className="mt-1 text-2xl font-semibold text-primary tabular">{stats.mfa}</div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-muted-foreground">{isKm ? 'ជាប់សោ (Lockout)' : 'Locked Accounts'}</div>
            <div className="mt-1 text-2xl font-semibold text-rose-600 tabular">{stats.locked}</div>
          </Card>
        </div>

        <Modal
          open={Boolean(showCreate || editingUser)}
          onClose={() => {
            setShowCreate(false);
            setEditingUser(null);
          }}
          title={
            editingUser
              ? `${isKm ? 'កែប្រែគណនី' : 'Edit User'}: ${editingUser.username}`
              : isKm
                ? 'បង្កើតអ្នកប្រើប្រាស់ថ្មី'
                : 'Create New ERP User'
          }
          size="lg"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (editingUser) updateUser.mutate();
              else createUser.mutate();
            }}
            className="space-y-4"
          >
              <div className="grid gap-3 md:grid-cols-3">
                {!editingUser && (
                  <>
                    <div className="space-y-1">
                      <label className="text-xs font-medium text-muted-foreground">Username *</label>
                      <Input required value={username} onChange={(e) => setUsername(e.target.value)} placeholder="sokha.accountant" />
                    </div>
                    <div className="space-y-1">
                      <label className="text-xs font-medium text-muted-foreground">Email *</label>
                      <Input required type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="sokha@ictbmc.com" />
                    </div>
                    <div className="space-y-1">
                      <label className="text-xs font-medium text-muted-foreground">Password (&gt;=12 chars, Aa1!) *</label>
                      <div className="flex gap-1.5">
                        <Input required type="text" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="StrongPass!2026" />
                        <Button type="button" variant="outline" size="sm" onClick={() => setPassword(generateStrongPassword())}>
                          Gen
                        </Button>
                      </div>
                    </div>
                  </>
                )}
                <div className="space-y-1">
                  <label className="text-xs font-medium text-muted-foreground">Full Name (EN) *</label>
                  <Input required value={fullNameEn} onChange={(e) => setFullNameEn(e.target.value)} />
                </div>
                <div className="space-y-1">
                  <label className="text-xs font-medium text-muted-foreground">Full Name (KM)</label>
                  <Input value={fullNameKm} onChange={(e) => setFullNameKm(e.target.value)} />
                </div>
                <div className="space-y-1">
                  <label className="text-xs font-medium text-muted-foreground">Phone</label>
                  <Input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+855 12 345 678" />
                </div>
              </div>

              <div className="space-y-2">
                <label className="text-xs font-medium text-muted-foreground">
                  {isKm ? 'ជ្រើសរើសតួនាទី (RBAC Roles)' : 'Assign Roles (FR-013)'}
                </label>
                <div className="flex flex-wrap gap-1.5 rounded-lg border p-3">
                  {roles.map((r) => {
                    const active = selectedRoles.includes(r.code);
                    return (
                      <button
                        key={r.code}
                        type="button"
                        onClick={() => toggleItem(selectedRoles, r.code, setSelectedRoles)}
                        className={`rounded-full border px-2.5 py-1 text-xs font-medium transition ${
                          active
                            ? 'border-primary bg-primary text-primary-foreground'
                            : 'border-border bg-card text-foreground hover:bg-accent'
                        }`}
                      >
                        {r.code} ({r.scope})
                      </button>
                    );
                  })}
                </div>
              </div>

              {branches.length > 0 && (
                <div className="space-y-2">
                  <label className="text-xs font-medium text-muted-foreground">
                    {isKm ? 'វិសាលភាពសាខា (Branch Scope)' : 'Assigned Branches'}
                  </label>
                  <div className="flex flex-wrap gap-2">
                    {branches.map((b) => {
                      const active = selectedBranches.includes(b.id);
                      return (
                        <button
                          key={b.id}
                          type="button"
                          onClick={() => toggleItem(selectedBranches, b.id, setSelectedBranches)}
                          className={`rounded-md border px-2.5 py-1 text-xs font-medium transition ${
                            active ? 'border-primary bg-primary/10 text-primary' : 'border-border bg-card hover:bg-accent'
                          }`}
                        >
                          {b.code} — {b.name_en}
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => {
                    setShowCreate(false);
                    setEditingUser(null);
                  }}
                >
                  {isKm ? 'បោះបង់' : 'Cancel'}
                </Button>
                <Button type="submit" disabled={createUser.isPending || updateUser.isPending}>
                  {editingUser ? (isKm ? 'រក្សាទុកការកែប្រែ' : 'Save Changes') : isKm ? 'បង្កើតគណនី' : 'Create User'}
                </Button>
              </div>
            </form>
        </Modal>

        <Modal
          open={Boolean(resetTarget)}
          onClose={() => setResetTarget(null)}
          title={resetTarget ? `Admin Reset Password — ${resetTarget.username}` : 'Admin Reset Password'}
          size="sm"
        >
          {resetTarget && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                userAction.mutate({
                  id: resetTarget.id,
                  action: 'reset-password',
                  body: { new_password: resetPasswordVal },
                });
              }}
              className="space-y-4"
            >
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-muted-foreground">
                  New Password for <span className="font-mono font-semibold text-foreground">{resetTarget.username}</span> (&gt;=12 chars, Aa1!)
                </label>
                <Input required value={resetPasswordVal} onChange={(e) => setResetPasswordVal(e.target.value)} />
              </div>
              <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
                <Button type="button" variant="outline" onClick={() => setResetTarget(null)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={userAction.isPending}>
                  Confirm Password Reset
                </Button>
              </div>
            </form>
          )}
        </Modal>

        {isLoading ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">Loading users...</Card>
        ) : (
          <DataTable columns={columns} data={users} />
        )}
      </div>
    </ErpShell>
  );
}
