'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { ColumnDef } from '@tanstack/react-table';
import { Archive, Download, FileSpreadsheet, UploadCloud } from 'lucide-react';
import { useLocale } from 'next-intl';
import { useState } from 'react';
import { DataTable } from '@/components/DataTable';
import { ErpShell } from '@/components/ErpShell';
import { Alert, Badge, Button, Card, CardContent, CardHeader, CardTitle, NativeSelect, PageHeader, StatusBadge } from '@/components/ui/primitives';
import { apiFetch, downloadAuthenticatedFile } from '@/lib/api';

interface ImportJobRow {
  id: string;
  entity_type: string;
  file_name: string;
  status: string;
  total_rows: number;
  success_rows: number;
  error_rows: number;
}

interface PtbInspectResult {
  archive_name: string;
  btrieve_dat_count: number;
  btrieve_tables: Array<{ file: string; size_bytes: number; format: string }>;
  metadata_files: string[];
  imported_jobs: Array<{ job_id: string; entity_type: string; success_rows: number; error_rows: number }>;
  btrieve_note: string;
}

export default function AdminImportsPage() {
  const isKm = useLocale() === 'km';
  const qc = useQueryClient();
  const [entityType, setEntityType] = useState('chart_of_accounts');
  const [ptbResult, setPtbResult] = useState<PtbInspectResult | null>(null);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const { data: jobs } = useQuery({
    queryKey: ['admin-imports'],
    queryFn: () => apiFetch<ImportJobRow[]>('/admin/imports'),
  });

  const inspectPtb = useMutation({
    mutationFn: async (file: File) => {
      const fd = new FormData();
      fd.append('file', file);
      return apiFetch<PtbInspectResult>('/admin/imports/peachtree/inspect-ptb', { method: 'POST', body: fd });
    },
    onSuccess: (res) => {
      setErr('');
      setPtbResult(res);
      setMsg(
        isKm
          ? `បានត្រួតពិនិត្យបណ្ណសារ ${res.archive_name} (${res.btrieve_dat_count} តារាង Btrieve, ${res.imported_jobs.length} កញ្ចប់បាននាំចូល)`
          : `Inspected ${res.archive_name}: ${res.btrieve_dat_count} Btrieve .DAT files cataloged, ${res.imported_jobs.length} embedded dataset(s) imported.`
      );
      qc.invalidateQueries({ queryKey: ['admin-imports'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const importCsv = useMutation({
    mutationFn: async (file: File) => {
      const fd = new FormData();
      fd.append('entity_type', entityType);
      fd.append('file', file);
      return apiFetch<{ job_id: string; success_rows: number; error_rows: number }>('/admin/imports/peachtree/csv', {
        method: 'POST',
        body: fd,
      });
    },
    onSuccess: (res) => {
      setErr('');
      setMsg(
        isKm
          ? `បាននាំចូល CSV Peachtree ជោគជ័យ ${res.success_rows} ជួរ (${res.error_rows} កំហុស)`
          : `Imported Peachtree CSV: ${res.success_rows} row(s) succeeded, ${res.error_rows} error(s).`
      );
      qc.invalidateQueries({ queryKey: ['admin-imports'] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const cols: ColumnDef<ImportJobRow>[] = [
    { accessorKey: 'entity_type', header: isKm ? 'ប្រភេទទិន្នន័យ' : 'Entity Type', cell: ({ row }) => <Badge tone="primary">{row.original.entity_type}</Badge> },
    { accessorKey: 'file_name', header: isKm ? 'ឈ្មោះឯកសារ' : 'File Name' },
    { accessorKey: 'total_rows', header: isKm ? 'សរុប' : 'Total' },
    { accessorKey: 'success_rows', header: isKm ? 'ជោគជ័យ' : 'Success' },
    { accessorKey: 'error_rows', header: isKm ? 'កំហុស' : 'Errors' },
    { accessorKey: 'status', header: isKm ? 'ស្ថានភាព' : 'Status', cell: ({ row }) => <StatusBadge status={row.original.status} /> },
  ];

  return (
    <ErpShell>
      <div className="space-y-5">
        <PageHeader
          icon={UploadCloud}
          title={isKm ? 'ការនាំចូលទិន្នន័យ និងបម្លែងពី Peachtree / Sage 50 (.ptb)' : 'Data Imports & Peachtree (.ptb / CSV) Migration'}
          description={isKm ? 'ពន្លាបណ្ណសារបម្រុងទុក .ptb របស់ Peachtree និងនាំចូលប្លង់គណនេយ្យ ទំនិញ (FIFO/LIFO/WAC) អតិថិជន និងអ្នកផ្គត់ផ្គង់' : 'Unpack Peachtree / Sage 50 .ptb backups and auto-map Peachtree CSV templates into ERP-BMC'}
        />

        {msg && <Alert tone="success">{msg}</Alert>}
        {err && <Alert tone="danger">{err}</Alert>}

        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 khmer-safe">
                <Archive className="size-4 text-primary" />
                {isKm ? 'ស្ដារ និងត្រួតពិនិត្យបណ្ណសារ .ptb (Peachtree)' : 'Peachtree .ptb Backup Unpacker & Restore'}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <p className="text-muted-foreground">
                {isKm
                  ? 'ផ្ទុកឡើងឯកសារ .ptb ឬ .zip ដើម្បីត្រួតពិនិត្យតារាង Pervasive Btrieve (.DAT) និងនាំចូលឯកសារ CSV/XML ដែលបង្កប់ដោយស្វ័យប្រវត្តិ។'
                  : 'Upload a Peachtree / Sage 50 .ptb (or .zip) backup archive to inspect Pervasive Btrieve (.DAT) tables and auto-import embedded CSV/XML datasets.'}
              </p>
              <label className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-lg border border-primary/40 bg-primary/5 px-3.5 text-xs font-medium text-primary hover:bg-primary/10">
                <UploadCloud className="size-4" />
                {inspectPtb.isPending ? (isKm ? 'កំពុងពន្លា .ptb...' : 'Inspecting .ptb...') : isKm ? 'ជ្រើសរើសឯកសារ .ptb / .zip' : 'Select Peachtree .ptb / .zip Backup'}
                <input
                  type="file"
                  accept=".ptb,.zip"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) inspectPtb.mutate(f);
                    e.target.value = '';
                  }}
                />
              </label>

              {ptbResult && (
                <div className="rounded-lg border bg-muted/20 p-3 space-y-2">
                  <p className="font-medium">{ptbResult.btrieve_note}</p>
                  {ptbResult.btrieve_tables.length > 0 && (
                    <div className="max-h-32 overflow-y-auto space-y-1 font-mono text-[11px]">
                      {ptbResult.btrieve_tables.map((t) => (
                        <div key={t.file} className="flex justify-between border-b py-0.5 last:border-0">
                          <span>{t.file}</span>
                          <span className="text-muted-foreground">{(t.size_bytes / 1024).toFixed(1)} KB</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2 khmer-safe">
                <FileSpreadsheet className="size-4 text-primary" />
                {isKm ? 'នាំចូល CSV Peachtree ដោយបម្លែងជួរឈរស្វ័យប្រវត្តិ' : 'Peachtree CSV Auto-Mapping Importer'}
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div className="grid gap-2 sm:grid-cols-2">
                <NativeSelect value={entityType} onChange={(e) => setEntityType(e.target.value)}>
                  <option value="chart_of_accounts">Chart of Accounts (Chart.csv)</option>
                  <option value="items">Inventory Items (Item.csv · LIFO/FIFO/WAC)</option>
                  <option value="customers">Customers (Customer.csv)</option>
                  <option value="vendors">Vendors / Suppliers (Vendor.csv)</option>
                </NativeSelect>
                <Button
                  size="sm"
                  variant="outline"
                  onClick={() => downloadAuthenticatedFile(`/admin/imports/peachtree/sample/${entityType}`, `peachtree_${entityType}_sample.csv`).catch((e) => setErr(e.message))}
                >
                  <Download className="size-3.5" /> {isKm ? 'ទាញយកគំរូ CSV' : 'Download Sample CSV'}
                </Button>
              </div>
              <label className="inline-flex h-9 cursor-pointer items-center gap-2 rounded-lg border bg-card px-3.5 text-xs font-medium hover:bg-accent">
                <UploadCloud className="size-4" />
                {importCsv.isPending ? (isKm ? 'កំពុងនាំចូល...' : 'Importing CSV...') : isKm ? 'ផ្ទុកឡើង Peachtree CSV' : 'Upload Peachtree CSV'}
                <input
                  type="file"
                  accept=".csv"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) importCsv.mutate(f);
                    e.target.value = '';
                  }}
                />
              </label>
            </CardContent>
          </Card>
        </div>

        <Card>
          <CardHeader><CardTitle className="khmer-safe">{isKm ? 'ប្រវត្តិការនាំចូលទិន្នន័យ' : 'Import Job History'}</CardTitle></CardHeader>
          <CardContent><DataTable columns={cols} data={jobs || []} /></CardContent>
        </Card>
      </div>
    </ErpShell>
  );
}
