'use client';

import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { Check, Copy, Loader2 } from 'lucide-react';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { ListCard, ListHeader } from './Shell';

type Connection = {
  id: string;
  person: string;
  email: string;
  mine: boolean;
  client: string;
  allow_actions: boolean;
  created_at: string;
  last_used_at: string | null;
  expires_at: string;
};

type Approval = {
  id: string;
  title: string;
  context: { record?: string; now?: Record<string, unknown> };
  arguments: { id?: string | number; body?: Record<string, unknown> };
  status: string;
  requested_by: string;
  created_at: string;
  expires_at: string;
  decided_by: string;
  decided_at: string | null;
  note: string;
  result_error: string;
};

type Call = {
  id: string;
  title: string;
  person: string;
  outcome: string;
  outcome_display: string;
  error: string;
  created_at: string;
};

export type ConnectorOverview = {
  /** Empty when the server cannot tell its public address. */
  url: string;
  actions_enabled: boolean;
  can_switch_all: boolean;
  connections: Connection[];
  approvals: Approval[];
  calls: Call[];
};

const APPROVAL: Record<string, { label: string; variant: 'default' | 'accent' | 'destructive' | 'muted' }> = {
  pending: { label: 'Waiting', variant: 'accent' },
  running: { label: 'Running', variant: 'accent' },
  done: { label: 'Approved', variant: 'default' },
  failed: { label: 'Approved, but it failed', variant: 'destructive' },
  rejected: { label: 'Rejected', variant: 'muted' },
  expired: { label: 'Expired', variant: 'muted' },
  cancelled: { label: 'Connection ended', variant: 'muted' },
};

/** Fixed to the Foundation's own time, so the server and browser agree. */
const when = (iso: string) =>
  new Date(iso).toLocaleString('en-GB', {
    day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', timeZone: 'Africa/Kampala',
  });

const words = (key: string) => key.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());

function show(value: unknown): string {
  if (value === null || value === undefined || value === '') return 'empty';
  if (typeof value === 'boolean') return value ? 'yes' : 'no';
  return typeof value === 'object' ? JSON.stringify(value) : String(value);
}

/** What an approval would set, one line each. `user` and `profile` are only
 *  how the access form groups its fields, so they are opened out. */
function changes(a: Approval) {
  const rows: { key: string; to: unknown; from?: unknown }[] = [];
  for (const [key, value] of Object.entries(a.arguments.body ?? {})) {
    const group = (key === 'user' || key === 'profile') && value && typeof value === 'object';
    for (const [name, to] of group ? Object.entries(value as object) : [[key, value] as const]) {
      const now = a.context.now;
      rows.push({ key: name, to, ...(now && name in now ? { from: now[name] } : {}) });
    }
  }
  return rows;
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="space-y-3 border-t border-border/40 pt-6">
      <h2 className="text-lg font-bold tracking-tight">{title}</h2>
      {children}
    </section>
  );
}

const Nothing = ({ children }: { children: React.ReactNode }) => (
  <p className="text-sm text-muted-foreground">{children}</p>
);

export default function ClaudeConnector({ data }: { data: ConnectorOverview }) {
  const router = useRouter();
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [copied, setCopied] = useState(false);
  const [deciding, setDeciding] = useState<{ approval: Approval; approve: boolean } | null>(null);
  const [note, setNote] = useState('');

  const waiting = data.approvals.filter((a) => a.status === 'pending');
  const decided = data.approvals.filter((a) => a.status !== 'pending');

  /** Post, then re-read the page, so what is shown is what the server holds. */
  const post = async (path: string, body: object) => {
    setBusy(path);
    setError('');
    try {
      const res = await fetch(`/api/admin/claude/${path}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      const answer = await res.json().catch(() => ({}));
      if (!res.ok) setError(String(answer?.detail || answer?.error || 'That did not work.'));
      else if (answer?.status === 'failed') setError(`Approved, but it failed: ${answer.result_error}`);
    } catch {
      setError('That did not work.');
    } finally {
      setBusy('');
      setDeciding(null);
      setNote('');
      router.refresh();
    }
  };

  const copy = async () => {
    await navigator.clipboard.writeText(data.url).catch(() => undefined);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <ListCard className="space-y-6">
      <ListHeader
        title="Claude"
        actions={
          data.can_switch_all ? (
            <Button
              variant="outline"
              disabled={busy !== ''}
              onClick={() => post('actions', { enabled: !data.actions_enabled })}
            >
              {data.actions_enabled ? 'Make everyone’s Claude read-only' : 'Allow changes again'}
            </Button>
          ) : null
        }
      />

      {error ? (
        <p role="alert" className="text-sm font-medium text-destructive">
          {error}
        </p>
      ) : null}
      {!data.actions_enabled ? (
        <p className="text-sm font-medium">Changes through Claude are switched off for everybody.</p>
      ) : null}

      <div className="space-y-3">
        {data.url ? (
          <>
            <p className="text-sm">
              To connect, open Claude, go to Settings, then Connectors, and add a custom connector with
              this address:
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <code className="min-w-0 break-all rounded-md bg-muted px-3 py-2 text-sm">{data.url}</code>
              <Button variant="outline" onClick={copy}>
                {copied ? <Check /> : <Copy />} {copied ? 'Copied' : 'Copy'}
              </Button>
            </div>
          </>
        ) : (
          <Nothing>
            Connecting is off: the server does not know its public address (CONNECTOR_BASE_URL).
          </Nothing>
        )}
      </div>

      <Section title="Waiting for approval">
        {waiting.length === 0 ? (
          <Nothing>
            Nothing is waiting. Changes to staff access and to where school fees are sent appear here when
            Claude asks for them.
          </Nothing>
        ) : (
          <ul className="space-y-3">
            {waiting.map((a) => (
              <li key={a.id} className="space-y-3 rounded-xl border border-border/40 p-4">
                <div>
                  <p className="font-semibold">
                    {a.title}
                    {a.context.record ? `: ${a.context.record}` : ''}
                  </p>
                  <p className="text-sm text-muted-foreground">
                    Asked through {a.requested_by}’s Claude on {when(a.created_at)}. Expires{' '}
                    {when(a.expires_at)}.
                  </p>
                </div>
                <dl className="space-y-1 text-sm">
                  {changes(a).map((row) => (
                    <div key={row.key} className="flex flex-wrap gap-x-2">
                      <dt className="text-muted-foreground">{words(row.key)}</dt>
                      <dd className="min-w-0 break-words">
                        {row.from !== undefined ? `${show(row.from)} → ` : ''}
                        <span className="font-medium">{show(row.to)}</span>
                      </dd>
                    </div>
                  ))}
                </dl>
                <div className="flex flex-wrap gap-2">
                  <Button disabled={busy !== ''} onClick={() => setDeciding({ approval: a, approve: true })}>
                    Approve
                  </Button>
                  <Button
                    variant="outline"
                    disabled={busy !== ''}
                    onClick={() => setDeciding({ approval: a, approve: false })}
                  >
                    Reject
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title="Connections">
        {data.connections.length === 0 ? (
          <Nothing>No Claude is connected.</Nothing>
        ) : (
          <ul className="divide-y divide-border/40">
            {data.connections.map((c) => (
              <li key={c.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <p className="font-medium">
                    {c.mine ? 'You' : c.person}{' '}
                    <span className="font-normal text-muted-foreground">{c.email}</span>
                  </p>
                  <p className="text-sm text-muted-foreground">
                    {c.allow_actions ? 'Can make changes' : 'Read-only'}. Connected {when(c.created_at)}
                    {c.last_used_at ? `, last used ${when(c.last_used_at)}` : ', not used yet'}. Ends{' '}
                    {when(c.expires_at)}.
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {c.allow_actions || c.mine ? (
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={busy !== ''}
                      onClick={() => post(`connections/${c.id}/actions`, { enabled: !c.allow_actions })}
                    >
                      {c.allow_actions ? 'Make read-only' : 'Allow changes'}
                    </Button>
                  ) : null}
                  <Button
                    variant="outline"
                    size="sm"
                    disabled={busy !== ''}
                    onClick={() => post(`connections/${c.id}/disconnect`, {})}
                  >
                    Disconnect
                  </Button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section title="What Claude did">
        {data.calls.length === 0 ? (
          <Nothing>Nothing yet. Every change Claude makes, or is refused, is listed here.</Nothing>
        ) : (
          <ul className="divide-y divide-border/40 text-sm">
            {data.calls.map((c) => (
              <li key={c.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                <span className="min-w-0">
                  <span className="font-medium">{c.title}</span>{' '}
                  <span className="text-muted-foreground">
                    {c.person}, {when(c.created_at)}
                  </span>
                  {c.error ? <span className="block break-words text-destructive">{c.error}</span> : null}
                </span>
                <Badge
                  variant={
                    c.outcome === 'done' ? 'default' : c.outcome === 'pending_approval' ? 'accent' : 'destructive'
                  }
                >
                  {c.outcome_display}
                </Badge>
              </li>
            ))}
          </ul>
        )}
      </Section>

      {decided.length ? (
        <Section title="Earlier requests">
          <ul className="divide-y divide-border/40 text-sm">
            {decided.map((a) => (
              <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                <span className="min-w-0">
                  <span className="font-medium">
                    {a.title}
                    {a.context.record ? `: ${a.context.record}` : ''}
                  </span>{' '}
                  <span className="text-muted-foreground">
                    {a.decided_by && a.decided_at
                      ? `${a.decided_by}, ${when(a.decided_at)}`
                      : when(a.created_at)}
                  </span>
                  {a.note ? <span className="block break-words">{a.note}</span> : null}
                  {a.result_error ? (
                    <span className="block break-words text-destructive">{a.result_error}</span>
                  ) : null}
                </span>
                <Badge variant={APPROVAL[a.status]?.variant ?? 'muted'}>
                  {APPROVAL[a.status]?.label ?? a.status}
                </Badge>
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      <Dialog open={deciding !== null} onOpenChange={(open) => !open && setDeciding(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              {deciding?.approve ? 'Approve' : 'Reject'}: {deciding?.approval.title}
              {deciding?.approval.context.record ? `, ${deciding.approval.context.record}` : ''}
            </DialogTitle>
            <DialogDescription>
              {deciding?.approve
                ? 'It runs once, now, as you.'
                : 'Nothing changes, and Claude is told it was rejected.'}
            </DialogDescription>
          </DialogHeader>
          <div className="space-y-2">
            <Label htmlFor="decision-note">Note (optional)</Label>
            <Textarea id="decision-note" rows={2} maxLength={500} value={note} onChange={(e) => setNote(e.target.value)} />
          </div>
          <DialogFooter>
            <Button variant="outline" disabled={busy !== ''} onClick={() => setDeciding(null)}>
              Cancel
            </Button>
            <Button
              variant={deciding?.approve ? 'default' : 'destructive'}
              disabled={busy !== ''}
              onClick={() =>
                deciding &&
                post(`approvals/${deciding.approval.id}/${deciding.approve ? 'approve' : 'reject'}`, { note })
              }
            >
              {busy ? <Loader2 className="animate-spin" /> : null}
              {deciding?.approve ? 'Approve and run' : 'Reject'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </ListCard>
  );
}
