'use client';

import { useQuery } from '@tanstack/react-query';
import { Bell } from 'lucide-react';
import { useTranslations } from 'next-intl';
import { ErpShell } from '@/components/ErpShell';
import { Badge, Card, CardContent, CardHeader, CardTitle, PageHeader } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface NotificationRow {
  id: string;
  title: string;
  body: string;
  is_read: boolean;
  channel: string;
}

export default function NotificationsPage() {
  const t = useTranslations('pages.notifications');
  const { data: rows } = useQuery({ queryKey: ['ntf-list'], queryFn: () => apiFetch<NotificationRow[]>('/notifications') });

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader icon={Bell} title={t('title')} description={t('desc')} />
        <Card>
          <CardHeader><CardTitle>Recent Notifications</CardTitle></CardHeader>
          <CardContent>
            {!rows || rows.length === 0 ? (
              <p className="text-sm text-muted-foreground">No notifications right now.</p>
            ) : (
              <div className="space-y-2.5">
                {rows.map((n) => (
                  <div key={n.id} className="flex items-start justify-between gap-3 rounded-lg border p-3">
                    <div>
                      <p className="font-medium text-sm">{n.title}</p>
                      <p className="text-xs text-muted-foreground">{n.body}</p>
                    </div>
                    <Badge tone={n.is_read ? 'default' : 'info'}>{n.channel}</Badge>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </ErpShell>
  );
}
