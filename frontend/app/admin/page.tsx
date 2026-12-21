import Link from 'next/link';
import { ArrowRight, Inbox } from 'lucide-react';

import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { api, can, getIdentity } from '@/lib/admin/api';
import { RESOURCE_BY_KEY } from '@/lib/admin/resources';
import OperationsMap, { type CountryFigures } from '@/components/admin/OperationsMap';
import AccountingBreakdowns from '@/components/admin/AccountingBreakdowns';
import AccountingDashboard, { type Accounting } from '@/components/admin/AccountingDashboard';

export const dynamic = 'force-dynamic';

type Stats = {
  inbox: { volunteers: number; contact: number; proposals: number; total: number };
  totals: Record<string, number>;
  giving: { total_cents: number; last_30_cents: number; count: number; count_30: number; currency: string };
  by_country: Omit<CountryFigures, 'schools'>[];
  schools_by_country: Record<string, number>;
  volunteers_by_interest: { interest: string; count: number }[];
  projects_by_stage: { stage: string; count: number }[];
};

function money(cents: number, currency: string) {
  return `${currency} ${(cents / 100).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

function Stat({ label, value, hint }: { label: string; value: string | number; hint?: string }) {
  return (
    <Card>
      <CardHeader className="pb-2">
        <CardDescription>{label}</CardDescription>
        <CardTitle className="text-3xl tabular">{value}</CardTitle>
      </CardHeader>
      {hint ? (
        <CardContent className="pt-0">
          <p className="text-xs text-muted-foreground">{hint}</p>
        </CardContent>
      ) : null}
    </Card>
  );
}

export default async function DashboardPage({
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
  if (!identity) return null;

  // The figures come from the Expenses and Gifts & Pledges boards and the
  // donations table, so they are only fetched for someone allowed to see them.
  // A failure there must not take the whole overview down with it. The two
  // requests are independent, so they go together.
  const showAccounting = can(identity, 'boards', 'view');
  const [stats, accounts] = await Promise.all([
    api.get<Stats>('/stats/'),
    showAccounting
      ? api
          .get<Accounting>(`/accounting/${display ? `?display=${display}` : ''}`)
          .catch(() => null)
      : null,
  ]);
  const t = stats.totals;

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          Good day, {identity.name.split(' ')[0]}
        </h1>
        <p className="mt-1 text-sm text-muted-foreground">
          {identity.position || identity.role_display}
          {identity.country ? ` · ${identity.country_label}` : ' · all countries'}
        </p>
      </div>


      {stats.by_country?.length ? (
        <OperationsMap
          countries={stats.by_country.map((c) => ({
            ...c,
            schools: stats.schools_by_country?.[c.code] ?? 0,
          }))}
        />
      ) : null}

      {accounts ? <AccountingDashboard data={accounts} /> : null}
      {accounts ? <AccountingBreakdowns data={accounts} /> : null}

      {can(identity, 'donations', 'view') ? (
        <section className="space-y-3">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">Giving</h2>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Stat label="Received, all time" value={money(stats.giving.total_cents, stats.giving.currency)} hint={`${stats.giving.count} donations`} />
            <Stat label="Last 30 days" value={money(stats.giving.last_30_cents, stats.giving.currency)} hint={`${stats.giving.count_30} donations`} />
            <Stat label="Newsletter" value={t.subscribers ?? 0} hint="Currently subscribed" />
            <Stat label="Published stories" value={`${t.news_published ?? 0} / ${t.news ?? 0}`} hint="Live on the website" />
          </div>
        </section>
      ) : null}

      <section className="space-y-3">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
          Across the programmes
        </h2>
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {(
            [
              ['mentors', 'Active mentors', t.mentors],
              ['mentees', 'Active mentees', t.mentees],
              ['pairings', 'Active pairings', t.pairings],
              ['projects', 'Science Fair projects', t.projects],
              ['schools', 'Schools', t.schools],
              ['scholarships', 'Bursaries', t.scholarships],
              ['team', 'Team on the website', t.team],
              ['magazine', 'Magazine issues', t.issues],
            ] as const
          )
            .filter(([key]) => can(identity, key, 'view'))
            .map(([key, label, value]) => (
              <Link key={key} href={`/admin/${key}`}>
                <Stat label={label} value={value ?? 0} />
              </Link>
            ))}
        </div>
      </section>

      {stats.volunteers_by_interest.length && can(identity, 'volunteers', 'view') ? (
        <section className="space-y-3">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
            Volunteers by area of interest
          </h2>
          <Card>
            <CardContent className="space-y-3 pt-6">
              {stats.volunteers_by_interest.map((row) => {
                const max = Math.max(...stats.volunteers_by_interest.map((r) => r.count), 1);
                const label =
                  RESOURCE_BY_KEY.volunteers.filters?.[1]?.options?.find((o) => o.value === row.interest)?.label ??
                  row.interest;
                return (
                  <div key={row.interest} className="flex items-center gap-3">
                    <span className="w-44 shrink-0 text-sm">{label}</span>
                    <div className="h-2 flex-1 overflow-hidden rounded-full bg-muted">
                      <div className="h-full rounded-full bg-accent" style={{ width: `${(row.count / max) * 100}%` }} />
                    </div>
                    <span className="w-8 text-right text-sm tabular">{row.count}</span>
                  </div>
                );
              })}
            </CardContent>
          </Card>
        </section>
      ) : null}
    </div>
  );
}
