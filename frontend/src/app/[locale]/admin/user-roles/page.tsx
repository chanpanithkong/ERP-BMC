'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Plus, ShieldCheck, Trash2, Users } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Modal, PageHeader, Select } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch } from '@/lib/api';

interface UserRoleRow {
  id: string;
  user_id: string;
  username: string;
  full_name_en: string;
  email: string;
  role_id: string;
  role_code: string;
  role_name_en: string;
  scope: string;
  created_at: string | null;
}

interface IamUser {
  id: string;
  username: string;
  full_name_en: string;
}

interface IamRole {
  code: string;
  short_code: string;
  scope: string;
}

export default function AdminUserRolesPage() {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [userId, setUserId] = useState('');
  const [roleCode, setRoleCode] = useState('');
  const [assignModalOpen, setAssignModalOpen] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: assignments = [], isLoading } = useQuery({
    queryKey: ['iam-user-roles-list'],
    queryFn: () => apiFetch<UserRoleRow[]>('/iam/user-roles'),
  });

  const { data: users = [] } = useQuery({
    queryKey: ['iam-users-list'],
    queryFn: () => apiFetch<IamUser[]>('/iam/users'),
  });

  const { data: roles = [] } = useQuery({
    queryKey: ['iam-roles-list'],
    queryFn: () => apiFetch<IamRole[]>('/iam/roles'),
  });

  const assignRole = useMutation({
    mutationFn: () =>
      apiFetch('/iam/user-roles', {
        method: 'POST',
        body: JSON.stringify({
          user_id: userId || users[0]?.id,
          role_code: roleCode || roles[0]?.code,
        }),
      }),
    onSuccess: () => {
      setErr('');
      setMsg(isKm ? 'បានផ្គូផ្គងតួនាទីជូនអ្នកប្រើប្រាស់។' : 'Role assigned to user.');
      qc.invalidateQueries({ queryKey: ['iam-user-roles-list'] });
      qc.invalidateQueries({ queryKey: ['iam-users-list'] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const removeRole = useMutation({
    mutationFn: (id: string) => apiFetch(`/iam/user-roles/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      setErr('');
      setMsg(isKm ? 'បានដកតួនាទីចេញពីអ្នកប្រើប្រាស់។' : 'Role assignment removed.');
      qc.invalidateQueries({ queryKey: ['iam-user-roles-list'] });
      qc.invalidateQueries({ queryKey: ['iam-users-list'] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const columns: ColumnDef<UserRoleRow>[] = [
    {
      accessorKey: 'username',
      header: isKm ? 'អ្នកប្រើប្រាស់' : 'User',
      cell: ({ row }) => (
        <div>
          <span className="font-mono font-semibold">{row.original.username}</span>{' '}
          <span className="text-xs text-muted-foreground">({row.original.full_name_en})</span>
        </div>
      ),
    },
    { accessorKey: 'email', header: 'Email' },
    {
      accessorKey: 'role_code',
      header: isKm ? 'តួនាទី' : 'Role Code',
      cell: ({ row }) => <Badge tone="primary">{row.original.role_code}</Badge>,
    },
    { accessorKey: 'scope', header: isKm ? 'វិសាលភាព' : 'Scope' },
    {
      id: 'act',
      header: isKm ? 'សកម្មភាព' : 'Actions',
      cell: ({ row }) => (
        <Button size="xs" variant="destructive" onClick={() => removeRole.mutate(row.original.id)}>
          <Trash2 className="size-3" />
          {isKm ? 'ដកចេញ' : 'Remove'}
        </Button>
      ),
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={ShieldCheck}
          title={isKm ? 'ការផ្គូផ្គងតួនាទីអ្នកប្រើប្រាស់ (UI-IAM-03)' : 'User Role Assignments (UI-IAM-03)'}
          description={
            isKm
              ? 'ចាត់តាំង និងដកតួនាទី RBAC សម្រាប់អ្នកប្រើប្រាស់ម្នាក់ៗ'
              : 'Assign or revoke RBAC roles across users with full audit logging'
          }
          actions={
            <div className="flex gap-2">
              <Link
                href="/admin/users"
                className="inline-flex h-8 items-center gap-1.5 rounded-md border bg-card px-3 text-xs font-medium hover:bg-accent"
              >
                <Users className="size-3.5" />
                {isKm ? 'បញ្ជីអ្នកប្រើប្រាស់' : 'Manage Users'}
              </Link>
              <Link
                href="/admin/roles"
                className="inline-flex h-8 items-center gap-1.5 rounded-md border bg-card px-3 text-xs font-medium hover:bg-accent"
              >
                {isKm ? 'តារាងសិទ្ធិ RBAC' : 'RBAC Matrix'}
              </Link>
              <Button size="sm" onClick={() => setAssignModalOpen(true)}>
                <Plus className="size-3.5" />
                {isKm ? 'ចាត់តាំងតួនាទី' : 'Assign Role'}
              </Button>
            </div>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Modal
          open={assignModalOpen}
          onClose={() => setAssignModalOpen(false)}
          title={isKm ? 'ផ្គូផ្គងតួនាទីថ្មី' : 'Assign Role to User'}
          size="md"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              assignRole.mutate(undefined, { onSuccess: () => setAssignModalOpen(false) });
            }}
            className="space-y-4"
          >
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'អ្នកប្រើប្រាស់' : 'User'}</label>
              <Select
                value={userId || users[0]?.id || ''}
                onChange={setUserId}
                options={users.map((u) => ({ value: u.id, label: `${u.username} — ${u.full_name_en}` }))}
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-muted-foreground">{isKm ? 'តួនាទី RBAC' : 'Role'}</label>
              <Select
                value={roleCode || roles[0]?.code || ''}
                onChange={setRoleCode}
                options={roles.map((r) => ({ value: r.code, label: `${r.code} (${r.scope})` }))}
              />
            </div>
            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button type="button" variant="outline" onClick={() => setAssignModalOpen(false)}>
                {isKm ? 'បោះបង់' : 'Cancel'}
              </Button>
              <Button type="submit" disabled={assignRole.isPending}>
                <Plus className="size-3.5" />
                {isKm ? 'ចាត់តាំងតួនាទី' : 'Assign Role'}
              </Button>
            </div>
          </form>
        </Modal>

        {isLoading ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">Loading assignments...</Card>
        ) : (
          <DataTable columns={columns} data={assignments} />
        )}
      </div>
    </ErpShell>
  );
}
