import Link from 'next/link';
import { ArrowRight } from 'lucide-react';

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { api, can, getIdentity, type Page } from '@/lib/admin/api';
import { showDays, showHours, type Row } from '@/lib/admin/events';
import OperationsMap, { type CountryFigures } from '@/components/admin/OperationsMap';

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

/**
 * The overview: what is waiting, then the headline figures.
 *
 * Kept to what somebody acts on when they open the dashboard. The accounting
 * charts and breakdowns have their own page, Finances, so this one loads
 * quickly and reads in one screen.
 */
export default async function DashboardPage() {
  const identity = await getIdentity();
  if (!identity) return null;

  const [stats, upcoming] = await Promise.all([
    api.get<Stats>('/stats/'),
    can(identity, 'events', 'view')
      ? api.get<Page<Row>>('/admin/events/?when=upcoming').catch(() => null)
      : null,
  ]);
  const comingUp = (upcoming?.results ?? []).slice(0, 3);
  const t = stats.totals;

  const waiting = (
    [
      ['volunteers', 'Volunteers waiting', stats.inbox.volunteers],
      ['contact-messages', 'Contact messages', stats.inbox.contact],
      ['proposals', 'Science Fair registrations', stats.inbox.proposals],
    ] as const
  ).filter(([key]) => can(identity, key, 'view'));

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

      {waiting.length ? (
        <section className="space-y-3">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">
            Waiting for you
          </h2>
          <div className="grid gap-4 sm:grid-cols-3">
            {waiting.map(([key, label, count]) => (
              <Link key={key} href={`/admin/${key}?status=new`}>
                <Stat label={label} value={count ?? 0} hint={count ? 'New, not yet looked at' : 'All caught up'} />
              </Link>
            ))}
          </div>
        </section>
      ) : null}

      {comingUp.length ? (
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">Coming up</h2>
            <Link
              href="/admin/calendar"
              className="inline-flex items-center gap-1 text-xs font-semibold text-muted-foreground hover:text-foreground"
            >
              Calendar <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            {comingUp.map((e) => (
              <Link key={e.id} href={`/admin/events/${e.id}`}>
                <Card className="h-full">
                  <CardHeader>
                    <CardDescription>
                      {[
                        showDays(String(e.starts_on ?? ''), String(e.ends_on ?? '')),
                        showHours(String(e.starts_at ?? ''), String(e.ends_at ?? '')),
                      ]
                        .filter(Boolean)
                        .join(', ')}
                    </CardDescription>
                    <CardTitle className="text-lg">{String(e.name)}</CardTitle>
                    <p className="text-xs text-muted-foreground">
                      {[e.stage_display, e.checklist ? `checklist ${e.checklist}` : ''].filter(Boolean).join(' · ')}
                    </p>
                  </CardHeader>
                </Card>
              </Link>
            ))}
          </div>
        </section>
      ) : null}

      {can(identity, 'donations', 'view') ? (
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-muted-foreground">Giving</h2>
            {can(identity, 'expenses', 'view') ? (
              <Link
                href="/admin/finances"
                className="inline-flex items-center gap-1 text-xs font-semibold text-muted-foreground hover:text-foreground"
              >
                Money in and out <ArrowRight className="h-3 w-3" />
              </Link>
            ) : null}
          </div>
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
              ['students', 'Students supported', t.students],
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

      {stats.by_country?.length ? (
        <OperationsMap
          countries={stats.by_country.map((c) => ({
            ...c,
            schools: stats.schools_by_country?.[c.code] ?? 0,
          }))}
        />
      ) : null}
    </div>
  );
}
