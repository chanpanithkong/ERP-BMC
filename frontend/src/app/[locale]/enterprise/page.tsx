'use client';

import { useQuery } from '@tanstack/react-query';
import { ErpShell } from '@/components/ErpShell';
import { apiFetch } from '@/lib/api';

export default function EnterpriseOptionalPage() {
  const { data: workOrders } = useQuery({ queryKey: ['mfg-wo'], queryFn: () => apiFetch<Array<{ id: string; doc_no: string; planned_qty: string; status: string }>>('/mfg/work-orders') });
  const { data: projects } = useQuery({ queryKey: ['prj-list'], queryFn: () => apiFetch<Array<{ id: string; project_code: string; name_en: string; budget_base: string; status: string }>>('/projects') });
  const { data: assets } = useQuery({ queryKey: ['fam-list'], queryFn: () => apiFetch<Array<{ id: string; asset_code: string; name_en: string; net_book_value_base: string; status: string }>>('/fixed-assets') });

  return (
    <ErpShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-xl font-bold">Optional Enterprise Modules (M11 Mfg, M12 Projects, M19 Fixed Assets)</h1>
          <p className="text-xs text-muted-foreground">Controlled via M24 System Feature Flags</p>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          <div className="rounded-xl border border-border bg-card p-4">
            <h2 className="text-sm font-bold">M11 Manufacturing Work Orders</h2>
            <p className="mt-1 text-xs text-muted-foreground">{workOrders?.length || 0} active/completed WOs</p>
          </div>
          <div className="rounded-xl border border-border bg-card p-4">
            <h2 className="text-sm font-bold">M12 Projects & Services</h2>
            <p className="mt-1 text-xs text-muted-foreground">{projects?.length || 0} active projects</p>
          </div>
          <div className="rounded-xl border border-border bg-card p-4">
            <h2 className="text-sm font-bold">M19 Fixed Assets Register</h2>
            <p className="mt-1 text-xs text-muted-foreground">{assets?.length || 0} registered assets</p>
          </div>
        </div>
      </div>
    </ErpShell>
  );
}
