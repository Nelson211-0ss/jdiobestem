'use client';

import { useState } from 'react';
import { Loader2 } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

export type ConnectRequest = {
  client: string;
  returns_to: string;
  days: number;
  /** False while a superuser has switched actions off for everybody. */
  actions_enabled: boolean;
};

type Who = { name: string; email: string; role: string; country: string };

/** The first message in Django's `{field: ["message"]}` or `{detail}` answer. */
function messageFrom(body: unknown) {
  if (!body || typeof body !== 'object') return 'That did not work. Try again.';
  const first = Object.values(body)[0];
  return String(Array.isArray(first) ? first[0] : first);
}

/**
 * Agreeing to let Claude use the dashboard.
 *
 * Reading only is the default: letting it act is the bigger decision, so it is
 * the one that has to be made on purpose. The password is asked for because
 * this outlasts the session it is granted from.
 */
export default function ConnectClaude({
  sealed,
  asked,
  identity,
}: {
  sealed: string;
  asked: ConnectRequest | null;
  identity: Who | null;
}) {
  const [password, setPassword] = useState('');
  const [actions, setActions] = useState(false);
  const [busy, setBusy] = useState<'allow' | 'deny' | null>(null);
  const [error, setError] = useState('');

  if (!asked || !identity) {
    const signIn = async () => {
      setBusy('allow');
      // Clears the stale cookie, or the sign-in page would send them away.
      await fetch('/api/admin/auth/logout', { method: 'POST' });
      window.location.reload();
    };
    return (
      <div className="space-y-4">
        <p className="text-sm text-muted-foreground">
          Your session has ended. Sign in, and you will come straight back here.
        </p>
        <Button type="button" onClick={signIn} disabled={busy !== null}>
          {busy ? <Loader2 className="animate-spin" /> : null} Sign in
        </Button>
      </div>
    );
  }

  const answer = async (allow: boolean) => {
    setBusy(allow ? 'allow' : 'deny');
    setError('');
    try {
      const res = await fetch('/api/admin/claude/authorize', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ request: sealed, allow, allow_actions: actions, password }),
      });
      const body = await res.json().catch(() => null);
      if (!res.ok || typeof body?.redirect_to !== 'string') {
        setError(messageFrom(body));
        setBusy(null);
        return;
      }
      window.location.assign(body.redirect_to);
    } catch {
      setError('That did not work. Try again.');
      setBusy(null);
    }
  };

  return (
    <form
      className="space-y-6"
      onSubmit={(e) => {
        e.preventDefault();
        void answer(true);
      }}
    >
      <p className="text-sm">
        {asked.client} will use the dashboard as{' '}
        <span className="font-semibold">{identity.name}</span> ({identity.email}):{' '}
        {identity.role}, {identity.country}. It sees what you can see, including student records,
        donations and messages.
      </p>

      <div className="flex items-start gap-3">
        <Checkbox
          id="allow-actions"
          className="mt-0.5"
          checked={actions}
          disabled={!asked.actions_enabled}
          onCheckedChange={(checked) => setActions(checked === true)}
        />
        <div className="space-y-1">
          <Label htmlFor="allow-actions">Let it make changes as me</Label>
          <p className="text-sm text-muted-foreground">
            {asked.actions_enabled
              ? 'It asks you before deleting, sending email, changing money records or the public website. Staff access and school payment details also wait for approval on the Claude page.'
              : 'Changes through Claude are switched off for everybody at the moment.'}
          </p>
        </div>
      </div>

      <div className="space-y-2">
        <Label htmlFor="connect-password">Your dashboard password</Label>
        <Input
          id="connect-password"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => {
            setPassword(e.target.value);
            setError('');
          }}
        />
      </div>

      {error ? (
        <p role="alert" className="text-sm font-medium text-destructive">
          {error}
        </p>
      ) : null}

      <div className="flex flex-wrap gap-2">
        <Button type="submit" variant="accent" disabled={busy !== null || !password}>
          {busy === 'allow' ? <Loader2 className="animate-spin" /> : null}
          Connect {asked.client}
        </Button>
        <Button type="button" variant="outline" disabled={busy !== null} onClick={() => answer(false)}>
          Cancel
        </Button>
      </div>

      <p className="text-sm text-muted-foreground">
        You go back to {asked.returns_to}. The connection lasts up to {asked.days} days, and you can
        end it at any time on the Claude page.
      </p>
    </form>
  );
}
