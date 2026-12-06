'use client';

import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AtSign, Download, History, MessageSquare, Paperclip, Send } from 'lucide-react';
import { useState } from 'react';
import { Alert, Badge, Button, Card } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';

interface ChatterFeedResponse {
  notes: Array<{
    id: string;
    author_name: string;
    message_type: string;
    body: string;
    mentioned_user_ids: string[];
    created_at: string | null;
  }>;
  attachments: Array<{
    id: string;
    file_name: string;
    mime_type: string;
    size_bytes: number;
    created_at: string | null;
  }>;
  audit_trail: Array<{
    id: string;
    action: string;
    entity_type: string;
    created_at: string | null;
  }>;
}

interface MentionUser {
  id: string;
  username: string;
  full_name_en: string;
}

export function DocumentChatter({
  entityType,
  entityId,
  isKm,
}: {
  entityType: string;
  entityId: string;
  isKm: boolean;
}) {
  const qc = useQueryClient();
  const [body, setBody] = useState('');
  const [tab, setTab] = useState<'ALL' | 'NOTES' | 'FILES' | 'AUDIT'>('ALL');
  const [err, setErr] = useState('');
  const [showMentions, setShowMentions] = useState(false);

  const safeEntityType = entityType.replace(/^\//, '').replace(/\//g, '_');

  const { data: feed } = useQuery({
    queryKey: ['doc-chatter', safeEntityType, entityId],
    queryFn: () => apiFetch<ChatterFeedResponse>(`/documents/chatter/${safeEntityType}/${entityId}`),
    enabled: Boolean(entityId),
  });

  const { data: users } = useQuery({
    queryKey: ['chatter-users'],
    queryFn: () => apiFetch<MentionUser[]>('/documents/chatter/users'),
  });

  const postNote = useMutation({
    mutationFn: () =>
      apiFetch(`/documents/chatter/${safeEntityType}/${entityId}`, {
        method: 'POST',
        body: JSON.stringify({ body }),
      }),
    onSuccess: () => {
      setErr('');
      setBody('');
      setShowMentions(false);
      qc.invalidateQueries({ queryKey: ['doc-chatter', safeEntityType, entityId] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const uploadAttachment = useMutation({
    mutationFn: async (file: File) => {
      const fd = new FormData();
      fd.append('entity_type', safeEntityType);
      fd.append('entity_id', entityId);
      fd.append('file', file);
      const uploaded = await apiFetch<{ id: string; file_name: string }>('/attachments/upload', {
        method: 'POST',
        body: fd,
      });
      await apiFetch(`/documents/chatter/${safeEntityType}/${entityId}`, {
        method: 'POST',
        body: JSON.stringify({
          body: `Uploaded attachment: ${uploaded.file_name}`,
          attachment_ids: [uploaded.id],
        }),
      });
      return uploaded;
    },
    onSuccess: () => {
      setErr('');
      qc.invalidateQueries({ queryKey: ['doc-chatter', safeEntityType, entityId] });
    },
    onError: (e: Error) => setErr(e.message),
  });

  const openAttachment = async (attachmentId: string) => {
    try {
      const res = await apiFetch<{ url: string }>(`/attachments/${attachmentId}/presigned`);
      window.open(res.url, '_blank', 'noopener');
    } catch (e) {
      setErr(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <Card className="p-4 space-y-3" data-testid="document-chatter">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <MessageSquare className="size-4 text-primary" />
          <h3 className="text-sm font-semibold khmer-safe">
            {isKm ? 'កំណត់ត្រា និងការសន្ទនាឯកសារ' : 'Document Chatter'}
          </h3>
        </div>
        <Badge tone="info">{(feed?.notes.length || 0) + (feed?.attachments.length || 0)}</Badge>
      </div>

      {err && <Alert tone="danger">{err}</Alert>}

      <div className="space-y-2 rounded-lg border bg-muted/20 p-2.5">
        <textarea
          rows={2}
          value={body}
          onChange={(e) => setBody(e.target.value)}
          placeholder={isKm ? 'សរសេរកំណត់ត្រា ឬប្រើ @username ដើម្បីរំលឹក...' : 'Write a note or type @username to notify...'}
          className="w-full rounded-md border bg-background px-2.5 py-1.5 text-xs focus:outline-none focus:ring-2 focus:ring-ring"
        />
        {showMentions && users && (
          <div className="flex flex-wrap gap-1 rounded border bg-card p-1.5">
            {users.map((u) => (
              <button
                key={u.id}
                type="button"
                onClick={() => {
                  setBody((prev) => `${prev ? prev + ' ' : ''}@${u.username} `);
                  setShowMentions(false);
                }}
                className="rounded border px-1.5 py-0.5 text-[11px] hover:bg-accent"
              >
                @{u.username}
              </button>
            ))}
          </div>
        )}
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-1.5">
            <Button type="button" size="xs" variant="outline" onClick={() => setShowMentions((v) => !v)}>
              <AtSign className="size-3" /> {isKm ? 'រំលឹក' : 'Mention'}
            </Button>
            <label className="inline-flex h-7 cursor-pointer items-center gap-1 rounded-md border bg-card px-2 text-xs font-medium hover:bg-accent">
              <Paperclip className="size-3" />
              {isKm ? 'ភ្ជាប់ឯកសារ' : 'Attach'}
              <input
                type="file"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0];
                  if (file) uploadAttachment.mutate(file);
                  e.target.value = '';
                }}
              />
            </label>
          </div>
          <Button size="xs" disabled={!body.trim() || postNote.isPending} onClick={() => postNote.mutate()}>
            <Send className="size-3" /> {isKm ? 'ផ្ញើ' : 'Post'}
          </Button>
        </div>
      </div>

      <div className="flex flex-wrap gap-1 border-b pb-2">
        {([
          ['ALL', isKm ? 'ទាំងអស់' : 'All'],
          ['NOTES', isKm ? 'កំណត់ត្រា' : `Notes (${feed?.notes.length || 0})`],
          ['FILES', isKm ? 'ឯកសារ' : `Files (${feed?.attachments.length || 0})`],
          ['AUDIT', isKm ? 'ប្រវត្តិ' : `Audit (${feed?.audit_trail.length || 0})`],
        ] as const).map(([key, label]) => (
          <Button key={key} size="xs" variant={tab === key ? 'default' : 'ghost'} onClick={() => setTab(key)}>
            {label}
          </Button>
        ))}
      </div>

      <div className="max-h-[420px] space-y-2 overflow-y-auto pr-1 text-xs">
        {(tab === 'ALL' || tab === 'NOTES') &&
          (feed?.notes || []).map((n) => (
            <div key={n.id} className="rounded-lg border p-2.5 space-y-1">
              <div className="flex items-center justify-between gap-2">
                <span className="font-semibold">{n.author_name}</span>
                <Badge tone={n.message_type === 'MENTION' ? 'warning' : 'default'}>{n.message_type}</Badge>
              </div>
              <p className="text-foreground/90 whitespace-pre-wrap">{n.body}</p>
              {n.created_at && <p className="text-[10px] font-mono text-muted-foreground">{n.created_at.slice(0, 19).replace('T', ' ')}</p>}
            </div>
          ))}

        {(tab === 'ALL' || tab === 'FILES') &&
          (feed?.attachments || []).map((a) => (
            <div key={a.id} className="flex items-center justify-between gap-2 rounded-lg border bg-muted/15 p-2">
              <div className="min-w-0">
                <p className="truncate font-medium">{a.file_name}</p>
                <p className="text-[10px] font-mono text-muted-foreground">{(a.size_bytes / 1024).toFixed(1)} KB</p>
              </div>
              <Button size="xs" variant="outline" onClick={() => openAttachment(a.id)}>
                <Download className="size-3" />
              </Button>
            </div>
          ))}

        {(tab === 'ALL' || tab === 'AUDIT') &&
          (feed?.audit_trail || []).map((au) => (
            <div key={au.id} className="flex items-center justify-between gap-2 rounded border-l-2 border-primary/50 bg-muted/10 px-2.5 py-1.5 text-[11px]">
              <span className="flex items-center gap-1 font-mono">
                <History className="size-3 text-muted-foreground" /> {au.action}
              </span>
              <span className="font-mono text-muted-foreground">{au.created_at?.slice(0, 16).replace('T', ' ')}</span>
            </div>
          ))}

        {feed && feed.notes.length === 0 && feed.attachments.length === 0 && feed.audit_trail.length === 0 && (
          <p className="py-4 text-center text-muted-foreground">{isKm ? 'មិនទាន់មានសកម្មភាពនៅឡើយទេ។' : 'No chatter notes or files yet.'}</p>
        )}
      </div>
    </Card>
  );
}
