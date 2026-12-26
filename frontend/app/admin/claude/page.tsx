import { notFound } from 'next/navigation';

import ClaudeConnector, { type ConnectorOverview } from '@/components/admin/ClaudeConnector';
import { ListCard, ListHeader } from '@/components/admin/Shell';
import { api, getIdentity } from '@/lib/admin/api';

export const dynamic = 'force-dynamic';

export const metadata = { title: 'Claude' };

/** Claude's connections, what it is waiting to be allowed, and what it did. */
export default async function ClaudePage() {
  const identity = await getIdentity();
  if (!identity) notFound();
  const data = await api.get<ConnectorOverview>('/connector/').catch(() => null);

  if (!data) {
    return (
      <ListCard>
        <ListHeader title="Claude" />
        <p className="text-sm text-muted-foreground">This could not be loaded just now.</p>
      </ListCard>
    );
  }
  return <ClaudeConnector data={data} />;
}
