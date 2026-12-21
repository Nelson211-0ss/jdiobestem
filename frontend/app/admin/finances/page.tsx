import { notFound } from 'next/navigation';

import AccountingBreakdowns from '@/components/admin/AccountingBreakdowns';
import AccountingDashboard, { type Accounting } from '@/components/admin/AccountingDashboard';
import { api, can, getIdentity } from '@/lib/admin/api';

export const dynamic = 'force-dynamic';

export const metadata = { title: 'Finances' };

/**
 * Money in and money out: the accounting charts and breakdowns.
 *
 * Moved off the overview so that page stays quick and short. Read from the
 * expenses and donations tables, through this person's country scope.
 */
export default async function FinancesPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  // Which currency to state everything in, if anyone has asked. The rate that
  // applies depends on each figure's own date, so the conversion is the
  // server's to do.
  const sp = await searchParams;
  const display = typeof sp.display === 'string' ? sp.display.slice(0, 3).toUpperCase() : '';
  const identity = await getIdentity();
  if (!identity || !can(identity, 'expenses', 'view')) notFound();

  const accounts = await api
    .get<Accounting>(`/accounting/${display ? `?display=${display}` : ''}`)
    .catch(() => null);

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Finances</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Money in and out over the last twelve months, from expenses and donations.
        </p>
      </div>
      {accounts ? (
        <>
          <AccountingDashboard data={accounts} />
          <AccountingBreakdowns data={accounts} />
        </>
      ) : (
        <p className="text-sm text-muted-foreground">The figures could not be loaded just now.</p>
      )}
    </div>
  );
}
