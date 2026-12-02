'use client';

import { useQuery } from '@tanstack/react-query';
import { Briefcase, Cpu, Factory, Landmark } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { ErpShell } from '@/components/ErpShell';
import { PageHeader, StatCard } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

export default function EnterpriseOptionalPage() {
  const t = useTranslations('pages.enterprise');
  const { data: workOrders } = useQuery({ queryKey: ['mfg-wo'], queryFn: () => apiFetch<Array<{ id: string }>>('/mfg/work-orders') });
  const { data: projects } = useQuery({ queryKey: ['prj-list'], queryFn: () => apiFetch<Array<{ id: string }>>('/projects') });
  const { data: assets } = useQuery({ queryKey: ['fam-list'], queryFn: () => apiFetch<Array<{ id: string }>>('/fixed-assets') });

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader icon={Cpu} title={t('title')} description={t('desc')} />

        <div className="grid gap-4 md:grid-cols-3">
          <StatCard icon={Factory} label={t('mfgTitle')} value={workOrders?.length || 0} hint={t('mfgCount')} tone="default" />
          <StatCard icon={Briefcase} label={t('prjTitle')} value={projects?.length || 0} hint={t('prjCount')} tone="info" />
          <StatCard icon={Landmark} label={t('famTitle')} value={assets?.length || 0} hint={t('famCount')} tone="gold" />
        </div>
      </div>
    </ErpShell>
  );
}
