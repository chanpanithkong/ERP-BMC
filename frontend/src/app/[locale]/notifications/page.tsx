'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Bell, CheckCheck } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { ErpShell } from '@/components/ErpShell';
import { Badge, Button, Card, CardContent, CardHeader, CardTitle, PageHeader } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface NotificationRow {
  id: string;
  title: string;
  body: string;
  is_read: boolean;
  channel: string;
}

export default function NotificationsPage() {
  const isKm = useLocale() === 'km';
  const t = useTranslations('pages.notifications');
  const qc = useQueryClient();
  const { data: rows } = useQuery({ queryKey: ['ntf-list'], queryFn: () => apiFetch<NotificationRow[]>('/notifications') });

  const markRead = useMutation({
    mutationFn: (id: string) => apiFetch(`/notifications/${id}/read`, { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['ntf-list'] }),
  });

  const markAllRead = useMutation({
    mutationFn: () => apiFetch('/notifications/mark-all-read', { method: 'POST' }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['ntf-list'] }),
  });

  const unreadCount = (rows || []).filter((r) => !r.is_read).length;

  return (
    <ErpShell>
      <div className="space-y-6">
        <PageHeader
          icon={Bell}
          title={t('title')}
          description={t('desc')}
          actions={
            unreadCount > 0 ? (
              <Button size="sm" variant="secondary" onClick={() => markAllRead.mutate()}>
                <CheckCheck className="mr-1.5 h-3.5 w-3.5" />
                {isKm ? `សម្គាល់ថាបានអានទាំងអស់ (${unreadCount})` : `Mark All Read (${unreadCount})`}
              </Button>
            ) : null
          }
        />
        <Card>
          <CardHeader><CardTitle className="khmer-safe">{isKm ? 'ការជូនដំណឹងថ្មីៗ' : 'Recent Notifications'}</CardTitle></CardHeader>
          <CardContent>
            {!rows || rows.length === 0 ? (
              <p className="text-sm text-muted-foreground">{isKm ? 'មិនមានការជូនដំណឹងនៅពេលនេះទេ។' : 'No notifications right now.'}</p>
            ) : (
              <div className="space-y-2.5">
                {rows.map((n) => (
                  <div key={n.id} className="flex items-start justify-between gap-3 rounded-lg border p-3">
                    <div>
                      <p className="font-medium text-sm">{n.title}</p>
                      <p className="text-xs text-muted-foreground">{n.body}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge tone={n.is_read ? 'default' : 'info'}>{n.channel}</Badge>
                      {!n.is_read && (
                        <Button size="sm" variant="outline" onClick={() => markRead.mutate(n.id)}>
                          {isKm ? 'សម្គាល់ថាបានអាន' : 'Mark Read'}
                        </Button>
                      )}
                    </div>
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
