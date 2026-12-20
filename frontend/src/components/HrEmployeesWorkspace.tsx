'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { ExternalLink, Fingerprint, RefreshCw, UserPlus, Users } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, Input, Modal, PageHeader, Select } from '@/components/ui/primitives';
import { Link } from '@/i18n/routing';
import { apiFetch } from '@/lib/api';

interface EmpRow {
  id: string;
  emp_code: string;
  full_name_en: string;
  full_name_km: string;
  position_title: string;
  nssf_no: string | null;
  tax_dependents: number;
  base_salary: string;
  is_active: boolean;
}

export function HrEmployeesWorkspace({ initialCreateOpen = false }: { initialCreateOpen?: boolean }) {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [showCreate, setShowCreate] = useState(initialCreateOpen);
  const [showBio, setShowBio] = useState(false);

  const [empCode, setEmpCode] = useState('');
  const [nameEn, setNameEn] = useState('');
  const [nameKm, setNameKm] = useState('');
  const [position, setPosition] = useState('Staff');
  const [phone, setPhone] = useState('');
  const [email, setEmail] = useState('');
  const [nationalId, setNationalId] = useState('');
  const [nssfNo, setNssfNo] = useState('');
  const [dependents, setDependents] = useState('0');
  const [isResident, setIsResident] = useState('true');
  const [joinDate, setJoinDate] = useState(new Date().toISOString().slice(0, 10));
  const [baseSalary, setBaseSalary] = useState('650.0000');
  const [allowance, setAllowance] = useState('50.0000');

  const [bioEmpCode, setBioEmpCode] = useState('');
  const [bioDate, setBioDate] = useState(new Date().toISOString().slice(0, 10));
  const [bioIn, setBioIn] = useState('08:00:00');
  const [bioOut, setBioOut] = useState('17:00:00');

  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: employees = [], isLoading, refetch } = useQuery({
    queryKey: ['hr-employees-dir'],
    queryFn: () => apiFetch<EmpRow[]>('/hr/employees'),
  });

  const createEmp = useMutation({
    mutationFn: () =>
      apiFetch<{ emp_code: string }>('/hr/employees', {
        method: 'POST',
        body: JSON.stringify({
          emp_code: empCode,
          full_name_en: nameEn,
          full_name_km: nameKm,
          position_title: position,
          phone: phone || null,
          email: email || null,
          national_id: nationalId || null,
          nssf_no: nssfNo || null,
          is_resident: isResident === 'true',
          tax_dependents: Number(dependents || 0),
          join_date: joinDate,
          base_salary_usd: baseSalary,
          default_allowance_usd: allowance,
        }),
      }),
    onSuccess: (res) => {
      setErr('');
      setMsg(`Employee ${res.emp_code} created.`);
      setEmpCode('');
      setNameEn('');
      setNameKm('');
      setShowCreate(false);
      qc.invalidateQueries({ queryKey: ['hr-employees-dir'] });
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const syncBiometric = useMutation({
    mutationFn: () =>
      apiFetch<{ inserted: number; skipped: number }>('/hr/attendance/biometric-sync', {
        method: 'POST',
        body: JSON.stringify({
          punches: [
            {
              emp_code: bioEmpCode || employees[0]?.emp_code || '',
              work_date: bioDate,
              check_in: bioIn,
              check_out: bioOut,
              device_id: 'ZK-PP-01',
            },
          ],
        }),
      }),
    onSuccess: (res) => {
      setErr('');
      setMsg(`Biometric sync finished: ${res.inserted} inserted, ${res.skipped} skipped.`);
      setShowBio(false);
    },
    onError: (e: Error) => {
      setMsg('');
      setErr(e.message);
    },
  });

  const columns: ColumnDef<EmpRow>[] = [
    {
      accessorKey: 'emp_code',
      header: isKm ? 'លេខកូដបុគ្គលិក' : 'Emp Code',
      cell: ({ row }) => <span className="font-mono font-semibold">{row.original.emp_code}</span>,
    },
    { accessorKey: 'full_name_en', header: isKm ? 'ឈ្មោះ (EN)' : 'Name (EN)' },
    { accessorKey: 'full_name_km', header: isKm ? 'ឈ្មោះ (KM)' : 'Name (KM)' },
    { accessorKey: 'position_title', header: isKm ? 'តួនាទី' : 'Position' },
    { accessorKey: 'nssf_no', header: isKm ? 'លេខ ប.ស.ស.' : 'NSSF No' },
    { accessorKey: 'tax_dependents', header: isKm ? 'អ្នកនៅក្នុងបន្ទុក' : 'Dependents' },
    {
      accessorKey: 'base_salary',
      header: isKm ? 'ប្រាក់ខែគោល' : 'Base Salary (USD)',
      cell: ({ row }) => <span className="tabular font-medium">${Number(row.original.base_salary || 0).toFixed(2)}</span>,
    },
    {
      accessorKey: 'is_active',
      header: isKm ? 'ស្ថានភាព' : 'Status',
      cell: ({ row }) => <Badge tone={row.original.is_active ? 'success' : 'neutral'}>{row.original.is_active ? 'ACTIVE' : 'INACTIVE'}</Badge>,
    },
    {
      id: 'act',
      header: isKm ? 'សកម្មភាព' : 'Actions',
      cell: ({ row }) => (
        <Link
          href={`/hr/employees/${row.original.id}`}
          className="inline-flex h-7 items-center gap-1 rounded-md border bg-card px-2 text-xs font-medium hover:bg-accent"
        >
          <ExternalLink className="size-3" />
          Detail
        </Link>
      ),
    },
  ];

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={Users}
          title={isKm ? 'បញ្ជីបុគ្គលិក (UI-HR-01)' : 'Employees Directory & Onboarding (UI-HR-01)'}
          description={isKm ? 'ចុះឈ្មោះបុគ្គលិកថ្មី ព័ត៌មាន ប.ស.ស. អ្នកនៅក្នុងបន្ទុក និងវត្តមានជីវមាត្រ' : 'Employee master records, NSSF & ToS dependents profile, and biometric terminal sync'}
          actions={
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" onClick={() => refetch()}>
                <RefreshCw className="size-3.5" />
                Refresh
              </Button>
              <Button variant="outline" size="sm" onClick={() => setShowBio((v) => !v)}>
                <Fingerprint className="size-3.5" />
                Biometric Punch
              </Button>
              <Button size="sm" onClick={() => setShowCreate((v) => !v)}>
                <UserPlus className="size-3.5" />
                {isKm ? 'ចុះឈ្មោះបុគ្គលិកថ្មី' : 'New Employee'}
              </Button>
            </div>
          }
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <Modal
          open={showCreate}
          onClose={() => setShowCreate(false)}
          title={isKm ? 'ចុះឈ្មោះបុគ្គលិកថ្មី' : 'Register New Employee'}
          size="lg"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              createEmp.mutate();
            }}
            className="grid gap-3 md:grid-cols-3"
          >
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">Employee Code *</label>
                <Input required value={empCode} onChange={(e) => setEmpCode(e.target.value)} placeholder="EMP-015" />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">Full Name (EN) *</label>
                <Input required value={nameEn} onChange={(e) => setNameEn(e.target.value)} placeholder="Chea Dara" />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">Full Name (KM)</label>
                <Input value={nameKm} onChange={(e) => setNameKm(e.target.value)} placeholder="ជា តារា" />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">Position Title *</label>
                <Input required value={position} onChange={(e) => setPosition(e.target.value)} />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">Base Salary (USD) *</label>
                <Input required type="number" step="any" value={baseSalary} onChange={(e) => setBaseSalary(e.target.value)} />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">Default Allowance (USD)</label>
                <Input type="number" step="any" value={allowance} onChange={(e) => setAllowance(e.target.value)} />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">Join Date *</label>
                <Input required type="date" value={joinDate} onChange={(e) => setJoinDate(e.target.value)} />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">NSSF Number</label>
                <Input value={nssfNo} onChange={(e) => setNssfNo(e.target.value)} placeholder="NSSF-KH-..." />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">ToS Tax Dependents</label>
                <Input type="number" min="0" value={dependents} onChange={(e) => setDependents(e.target.value)} />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">Tax Residency (Cambodia)</label>
                <Select
                  value={isResident}
                  onChange={setIsResident}
                  searchable={false}
                  options={[
                    { value: 'true', label: 'Resident (Progressive ToS 0%-20%)' },
                    { value: 'false', label: 'Non-Resident (Flat 20%)' },
                  ]}
                />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">National ID</label>
                <Input value={nationalId} onChange={(e) => setNationalId(e.target.value)} />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">Phone / Email</label>
                <div className="grid grid-cols-2 gap-1.5">
                  <Input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="Phone" />
                  <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="Email" />
                </div>
              </div>
              <div className="flex justify-end gap-2 border-t border-border pt-4 md:col-span-3">
                <Button type="button" variant="outline" onClick={() => setShowCreate(false)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={createEmp.isPending}>
                  {createEmp.isPending ? 'Saving...' : 'Save Employee'}
                </Button>
              </div>
            </form>
        </Modal>

        <Modal
          open={showBio}
          onClose={() => setShowBio(false)}
          title="Sync Biometric Terminal Attendance Punch (INT-10)"
          size="lg"
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              syncBiometric.mutate();
            }}
            className="grid gap-3 md:grid-cols-2"
          >
            <div className="space-y-1 md:col-span-2">
              <label className="text-xs font-medium text-muted-foreground">Employee</label>
              <Select
                value={bioEmpCode || employees[0]?.emp_code || ''}
                onChange={setBioEmpCode}
                options={employees.map((em) => ({ value: em.emp_code, label: `${em.emp_code} — ${em.full_name_en}` }))}
              />
            </div>
            <div className="space-y-1">
              <label className="text-xs font-medium text-muted-foreground">Work Date</label>
              <Input type="date" value={bioDate} onChange={(e) => setBioDate(e.target.value)} />
            </div>
            <div className="grid grid-cols-2 gap-2">
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">Check In</label>
                <Input value={bioIn} onChange={(e) => setBioIn(e.target.value)} />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium text-muted-foreground">Check Out</label>
                <Input value={bioOut} onChange={(e) => setBioOut(e.target.value)} />
              </div>
            </div>
            <div className="flex justify-end gap-2 border-t border-border pt-4 md:col-span-2">
              <Button type="button" variant="outline" onClick={() => setShowBio(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={syncBiometric.isPending}>
                Ingest Punch
              </Button>
            </div>
          </form>
        </Modal>

        {isLoading ? (
          <Card className="p-8 text-center text-sm text-muted-foreground">Loading employees...</Card>
        ) : (
          <DataTable columns={columns} data={employees} />
        )}
      </div>
    </ErpShell>
  );
}
