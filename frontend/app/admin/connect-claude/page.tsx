import ConnectClaude, { type ConnectRequest } from '@/components/admin/ConnectClaude';
import { FormShell } from '@/components/admin/Shell';
import { api, ApiError, getIdentity } from '@/lib/admin/api';

export const dynamic = 'force-dynamic';

export const metadata = { title: 'Connect Claude' };

/**
 * Where Claude sends somebody who is connecting it.
 *
 * The backend has checked and sealed what is being asked (`request`), and
 * middleware has made sure they signed in on the way. This shows what they
 * would be agreeing to and as whom.
 */
export default async function ConnectClaudePage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const sp = await searchParams;
  const sealed = typeof sp.request === 'string' ? sp.request : '';
  const identity = await getIdentity();

  if (!identity) {
    // The cookie is there but its session has ended.
    return (
      <div className="p-6">
        <FormShell title="Sign in again">
          <ConnectClaude sealed={sealed} asked={null} identity={null} />
        </FormShell>
      </div>
    );
  }

  let asked: ConnectRequest | null = null;
  let problem = 'Open this page from Claude: Settings, Connectors, then Connect.';
  if (sealed) {
    try {
      asked = await api.get<ConnectRequest>(
        `/connector/authorize/?request=${encodeURIComponent(sealed)}`
      );
    } catch (err) {
      problem = err instanceof ApiError ? err.message : 'The dashboard service is not responding.';
    }
  }

  return (
    <FormShell title={`Connect ${asked?.client ?? 'Claude'}`}>
      {asked ? (
        <ConnectClaude
          sealed={sealed}
          asked={asked}
          identity={{
            name: identity.name,
            email: identity.email,
            role: identity.role_display,
            country: identity.country_label,
          }}
        />
      ) : (
        <p role="alert" className="text-sm text-muted-foreground">
          {problem}
        </p>
      )}
    </FormShell>
  );
}
