import Link from 'next/link';
import { notFound } from 'next/navigation';
import { AlertCircle, CalendarDays, Check, ExternalLink, MapPin, Pencil, Plus, UserRound } from 'lucide-react';

import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import ExportMenu from '@/components/admin/ExportMenu';
import RelatedRecords from '@/components/admin/RelatedRecords';
import ResourceDetail from '@/components/admin/ResourceDetail';
import EventFields from '@/components/admin/events/EventFields';
import FeedbackEntry from '@/components/admin/events/FeedbackEntry';
import { FeedbackForms, FeedbackTotals } from '@/components/admin/events/FeedbackResults';
import StageBar from '@/components/admin/events/StageBar';
import { ChecklistSheet, PeopleSheet, ProgrammeSheet, RefundSheet } from '@/components/admin/events/sheets';
import { api, can, getIdentity, getOptionLists, type Page } from '@/lib/admin/api';
import {
  addDays, showDate, showDays, showHours, type EventRecord, type EventSummary, type Row,
} from '@/lib/admin/events';
import { RESOURCE_BY_KEY, relatedFor } from '@/lib/admin/resources';
import { formatAmount } from '@/lib/format';
import { cn } from '@/lib/utils';

export const dynamic = 'force-dynamic';

export const metadata = { title: 'Event' };

/** Each tab, and the access it needs. Tabs are addresses, so one can be sent
 *  to a colleague and the back button does what it says. */
const TABS = [
  { key: 'overview', label: 'Overview', resource: 'events' },
  { key: 'checklist', label: 'Checklist', resource: 'event-tasks' },
  { key: 'programme', label: 'Programme', resource: 'event-sessions' },
  { key: 'people', label: 'People', resource: 'event-attendees' },
  { key: 'money', label: 'Money', resource: 'event-refunds' },
  { key: 'feedback', label: 'Feedback', resource: 'event-feedback' },
  { key: 'wrap-up', label: 'Wrap-up', resource: 'events' },
] as const;

type Tab = (typeof TABS)[number]['key'];

/** More than one of each, where the label is not a plural. */
const PLURAL: Record<string, string> = {
  student: 'students',
  guardian: 'parents and guardians',
  teacher: 'teachers',
  mentor: 'mentors',
  staff: 'staff and volunteers',
  guest: 'guests',
};

/** More than any one event's sheet will hold, and the most the API will send. */
const WHOLE_SHEET = 500;

function Figure({ label, value, hint, href }: { label: string; value: string; hint?: string; href: string }) {
  return (
    <Link href={href} className="rounded-xl border border-border/50 p-4 transition-colors hover:bg-muted/50">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="mt-1 text-xl font-bold tracking-tight tabular">{value}</p>
      {hint ? <p className="mt-0.5 text-xs text-muted-foreground">{hint}</p> : null}
    </Link>
  );
}

function Notice({ children }: { children: React.ReactNode }) {
  return (
    <p className="flex items-start gap-2 rounded-xl bg-[hsl(var(--tint-warn-bg))] px-4 py-3 text-sm text-[hsl(var(--tint-warn-fg))]">
      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <span>{children}</span>
    </p>
  );
}

function LeftToDo({ items }: { items: string[] }) {
  return items.length ? (
    <ul className="space-y-1.5 text-sm">
      {items.map((item) => (
        <li key={item} className="flex items-start gap-2">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" aria-hidden="true" />
          {item}
        </li>
      ))}
    </ul>
  ) : (
    <p className="flex items-center gap-2 text-sm">
      <Check className="h-4 w-4" aria-hidden="true" /> Nothing is missing.
    </p>
  );
}

const H2 = ({ children }: { children: React.ReactNode }) => (
  <h2 className="mb-3 text-lg font-bold tracking-tight">{children}</h2>
);

export default async function EventPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { id } = await params;
  const identity = await getIdentity();
  if (!identity || !can(identity, 'events', 'view') || !/^\d+$/.test(id)) notFound();

  let event: EventRecord;
  try {
    event = await api.get<EventRecord>(`/admin/events/${id}/`);
  } catch {
    // Often the country scope doing its job rather than a missing event.
    notFound();
  }

  const tabs = TABS.filter((t) => can(identity, t.resource, 'view'));
  const sp = await searchParams;
  const tab: Tab = tabs.find((t) => t.key === sp.tab)?.key ?? 'overview';
  const here = (key: Tab) => `/admin/events/${id}${key === 'overview' ? '' : `?tab=${key}`}`;
  const { summary } = event;

  const sheet = async (resource: string) =>
    (await api.get<Page<Row>>(`/admin/${resource}/?event=${id}&page_size=${WHOLE_SHEET}`)).results;
  const allowed = (resource: string) => ({
    canAdd: can(identity, resource, 'add'),
    canChange: can(identity, resource, 'change'),
    canDelete: can(identity, resource, 'delete'),
  });
  const editable = can(identity, 'events', 'change');
  const happened = ['on_the_day', 'wrap_up', 'closed'].includes(event.stage);
  const over = ['wrap_up', 'closed'].includes(event.stage);

  const resource = RESOURCE_BY_KEY.events;
  const exportHref =
    `/api/admin/events/${id}/export?title=${encodeURIComponent('Event report')}` +
    `&fields=${[
      ...resource.fields.filter((f) => f.name !== 'notes'),
      { name: 'outcome', label: 'What came of it' },
      { name: 'do_differently', label: 'What to do differently' },
    ]
      // The words a person reads, not the stored value: "Planning", a name.
      .map((f) => {
        const readable = [`${f.name}_display`, `${f.name}_name`].find((key) => key in event);
        return `${readable ?? f.name}:${encodeURIComponent(f.label)}`;
      })
      .join(',')}`;

  let body: React.ReactNode;

  if (tab === 'checklist') {
    const [rows, options] = await Promise.all([sheet('event-tasks'), getOptionLists(['staff'])]);
    const late = rows.filter((r) => r.is_overdue);
    body = (
      <div className="space-y-8">
        {late.length ? (
          <Notice>
            Past due: {late.map((r) => `${r.title} (${showDate(String(r.due), { day: 'numeric', month: 'short' })})`).join(', ')}.
          </Notice>
        ) : null}
        {(
          [
            ['before', 'Before'],
            ['on_the_day', 'On the day'],
            ['after', 'After'],
          ] as const
        ).map(([phase, label]) => (
          <section key={phase}>
            <H2>{label}</H2>
            <ChecklistSheet
              event={event.id}
              phase={phase}
              rows={rows.filter((r) => r.phase === phase)}
              staff={options.staff}
              {...allowed('event-tasks')}
            />
          </section>
        ))}
        <p className="text-xs text-muted-foreground">
          Due dates follow the event&rsquo;s date and move with it. Type one in to fix it.
        </p>
      </div>
    );
  } else if (tab === 'programme') {
    const rows = await sheet('event-sessions');
    const days: { value: string; label: string }[] = [];
    for (let day = event.starts_on; day && day <= (event.ends_on ?? event.starts_on!) && days.length < 31; day = addDays(day, 1)) {
      days.push({ value: day, label: showDate(day, { weekday: 'short', day: 'numeric', month: 'short' }) });
    }
    body = <ProgrammeSheet event={event.id} rows={rows} days={days} {...allowed('event-sessions')} />;
  } else if (tab === 'people') {
    const [rows, options] = await Promise.all([
      sheet('event-attendees'),
      getOptionLists(['schools', 'students', 'mentees', 'mentors']),
    ]);
    const press = rows.filter((r) => r.for_interview);
    const { people } = summary;
    body = (
      <div className="space-y-5">
        <p className="text-sm text-muted-foreground">
          <strong className="text-foreground">{people.attended} attended</strong>
          {people.by_role
            .map((r) => ` · ${r.count} ${r.count === 1 ? r.label.toLowerCase() : PLURAL[r.role] ?? r.label.toLowerCase()}`)
            .join('')}
          {people.schools ? ` · ${people.schools} ${people.schools === 1 ? 'school or organisation' : 'schools and organisations'}` : ''}
          {people.listed > people.attended ? ` · ${people.listed} on the list` : ''}
        </p>
        {press.length ? (
          <p className="text-sm">
            <span className="font-semibold">Down to speak to the press:</span>{' '}
            {press.map((r) => `${r.name} (${String(r.role_display).toLowerCase()})`).join(', ')}
          </p>
        ) : null}
        <PeopleSheet
          event={event.id}
          rows={rows}
          schools={options.schools}
          students={options.students}
          mentees={options.mentees}
          mentors={options.mentors}
          happened={happened}
          {...allowed('event-attendees')}
        />
      </div>
    );
  } else if (tab === 'money') {
    const mayExpense = can(identity, 'expenses', 'view');
    const [rows, people, options] = await Promise.all([
      sheet('event-refunds'),
      can(identity, 'event-attendees', 'view') ? sheet('event-attendees') : [],
      getOptionLists(['staff', 'currencies', ...(mayExpense ? ['expenses'] : [])]),
    ]);
    const refunds = summary.refunds as NonNullable<EventSummary['refunds']>;
    const single = refunds.totals.length === 1 ? refunds.totals[0] : null;
    // The expense form, filled in from the sheet. Somebody still reads it and
    // presses Create: money goes in the books because a person put it there.
    const record = single
      ? `/admin/expenses/new?${new URLSearchParams({
          name: `Transport refunds: ${event.name}`.slice(0, 300),
          incurred_on: String(event.refunds_paid_on ?? event.starts_on ?? ''),
          category: 'Travel and transport',
          amount: single.amount,
          currency: single.currency,
          paid_by: String(event.refunds_paid_by ?? ''),
          country: String(event.country ?? ''),
          event: id,
        })}`
      : null;
    body = (
      <div className="space-y-10">
        <section>
          <H2>Transport refunds</H2>
          <RefundSheet
            event={event.id}
            rows={rows}
            people={people}
            currency={event.currency}
            currencies={options.currencies}
            {...allowed('event-refunds')}
          />
          {refunds.count ? (
            <p className="mt-4 text-sm">
              <strong className="text-base tabular text-foreground">{refunds.total}</strong> to {refunds.count}{' '}
              {refunds.count === 1 ? 'person' : 'people'}
              {refunds.unsigned ? `, ${refunds.unsigned} not signed for` : ', all signed for'}
            </p>
          ) : null}
        </section>

        {refunds.count ? (
          <section className="space-y-4">
            <H2>Signing it off</H2>
            {refunds.recorded ? (
              refunds.agrees === false ? (
                <Notice>
                  The sheet comes to {refunds.total}
                  {refunds.expense ? `, but the expense that records it is ${refunds.expense.amount}` : ', which is not what the expense says'}.
                </Notice>
              ) : null
            ) : (
              <Notice>These refunds are not in the expenses yet.</Notice>
            )}
            <EventFields
              id={event.id}
              values={event}
              canChange={editable}
              fields={[
                { name: 'refunds_paid_by', label: 'Paid out by', type: 'select', options: options.staff },
                { name: 'refunds_paid_on', label: 'Paid out on', type: 'date' },
                ...(mayExpense
                  ? [{
                      name: 'refund_expense', label: 'Recorded as this expense', type: 'select' as const,
                      options: options.expenses, wide: true,
                      help: 'The one entry in the expenses that covers the whole sheet.',
                    }]
                  : []),
                { name: 'refunds_signed_off', label: 'They have signed and dated the sheet', type: 'boolean', wide: true },
              ]}
            />
            {!refunds.recorded && record && can(identity, 'expenses', 'add') ? (
              <Button variant="outline" asChild>
                <Link href={record}>
                  <Plus /> Add {refunds.total} to the expenses
                </Link>
              </Button>
            ) : null}
          </section>
        ) : null}

        {summary.costs ? (
          <section>
            <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="text-lg font-bold tracking-tight">What it cost</h2>
              <p className="text-sm text-muted-foreground">
                {event.budget ? `Budget ${formatAmount(event.budget, event.currency)}` : ''}
              </p>
            </div>
            {summary.costs.over_budget ? <Notice>This event has gone over its budget.</Notice> : null}
            {summary.costs.rows.length ? (
              <table className="mt-3 w-full text-sm">
                <tbody className="divide-y divide-border/40">
                  {summary.costs.rows.map((row) => (
                    <tr key={row.id}>
                      <td className="py-2 pr-3">
                        <Link href={`/admin/expenses/${row.id}`} className="font-medium underline-offset-4 hover:underline">
                          {row.name}
                        </Link>
                        <span className="block text-xs text-muted-foreground">
                          {[showDate(row.date), row.category, row.approval].filter(Boolean).join(' · ')}
                        </span>
                      </td>
                      <td className="whitespace-nowrap py-2 text-right tabular">{row.amount}</td>
                    </tr>
                  ))}
                  <tr className="font-semibold">
                    <td className="py-2">Total</td>
                    <td className="py-2 text-right tabular">{summary.costs.total || '\u2014'}</td>
                  </tr>
                </tbody>
              </table>
            ) : (
              <p className="text-sm text-muted-foreground">
                No expenses yet. An expense counts here once this event is chosen on it.
              </p>
            )}
            {can(identity, 'expenses', 'add') ? (
              <Button variant="outline" size="sm" className="mt-3" asChild>
                <Link
                  href={`/admin/expenses/new?${new URLSearchParams({
                    event: id,
                    country: String(event.country ?? ''),
                    currency: event.currency,
                    incurred_on: event.starts_on ?? '',
                  })}`}
                >
                  <Plus /> Add an expense
                </Link>
              </Button>
            ) : null}
          </section>
        ) : null}
      </div>
    );
  } else if (tab === 'feedback') {
    const rows = await sheet('event-feedback');
    body = (
      <div className="space-y-8">
        {rows.length ? null : (
          <p className="text-sm text-muted-foreground">No forms entered yet.</p>
        )}
        <FeedbackTotals feedback={summary.feedback} />
        {can(identity, 'event-feedback', 'add') ? (
          <FeedbackEntry event={event.id} entered={rows.length} />
        ) : null}
        {rows.length ? (
          <section>
            <H2>In their words</H2>
            <FeedbackForms rows={rows} canEdit={can(identity, 'event-feedback', 'change')} />
          </section>
        ) : null}
      </div>
    );
  } else if (tab === 'wrap-up') {
    const options = await getOptionLists(['stories']);
    body = (
      <div className="space-y-10">
        <section>
          <H2>Still missing</H2>
          <LeftToDo items={summary.left_to_do} />
        </section>
        <section>
          <H2>The closing note</H2>
          <EventFields
            id={event.id}
            values={event}
            canChange={editable}
            fields={[
              { name: 'outcome', label: 'What came of it', type: 'textarea', wide: true },
              { name: 'do_differently', label: 'What to do differently next time', type: 'textarea', wide: true },
              {
                name: 'papers_location', label: 'Where the signed sheets are kept', type: 'text', wide: true,
                help: 'The sheets carry names, phone numbers and signatures, so they stay on paper and are not uploaded here.',
              },
              {
                name: 'photos_link', label: 'Link to the photo folder', type: 'text', wide: true,
                help: 'Starting with https://. Whoever may open the folder is set where the folder is.',
              },
              { name: 'news_story', label: 'Story on the website', type: 'select', options: options.stories, wide: true },
            ]}
          />
        </section>
      </div>
    );
  } else {
    const { people, feedback, refunds, costs } = summary;
    const overall = feedback.ratings.find((r) => r.name === 'overall')?.average ?? null;
    const history = relatedFor('events').find((r) => r.resource === 'activity');
    // Only what has been filled in: an idea is one line, not twenty dashes.
    // What the heading already says is left out as well.
    const shown = {
      ...resource,
      fields: resource.fields.filter(
        (f) =>
          !['kind', 'stage', 'starts_on', 'ends_on', 'starts_at', 'ends_at', 'venue', 'town', 'lead'].includes(f.name) &&
          event[f.name] !== null && event[f.name] !== undefined && event[f.name] !== ''
      ),
    };
    body = (
      <div className="space-y-8">
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          {can(identity, 'event-tasks', 'view') ? (
            <Figure label="Checklist done" value={String(event.checklist || '\u2014')} href={here('checklist')} />
          ) : null}
          {can(identity, 'event-attendees', 'view') ? (
            happened ? (
              <Figure
                label="Attended"
                value={String(people.attended)}
                hint={event.expected_people ? `${event.expected_people} expected` : undefined}
                href={here('people')}
              />
            ) : (
              <Figure
                label="On the list"
                value={String(people.listed)}
                hint={event.expected_people ? `${event.expected_people} expected` : undefined}
                href={here('people')}
              />
            )
          ) : null}
          {refunds ? (
            <Figure
              label={costs ? 'Cost so far' : 'Refunds paid'}
              value={(costs ? costs.total : refunds.total) || '\u2014'}
              hint={costs && refunds.count && !refunds.recorded ? `${refunds.total} in refunds not included` : undefined}
              href={here('money')}
            />
          ) : null}
          {can(identity, 'event-feedback', 'view') ? (
            <Figure
              label="Overall rating"
              value={overall === null ? '\u2014' : `${overall.toFixed(1)} of 5`}
              hint={feedback.count ? `${feedback.count} ${feedback.count === 1 ? 'form' : 'forms'}` : undefined}
              href={here('feedback')}
            />
          ) : null}
        </div>

        {over && summary.left_to_do.length ? (
          <section>
            <H2>Still missing</H2>
            <LeftToDo items={summary.left_to_do} />
          </section>
        ) : null}

        {event.outcome ? (
          <section>
            <H2>What came of it</H2>
            <p className="whitespace-pre-wrap text-sm">{String(event.outcome)}</p>
          </section>
        ) : null}

        <div className="grid items-start gap-6 xl:grid-cols-[minmax(0,1fr)_22rem]">
          <ResourceDetail resource={shown} record={event} />
          {history ? <RelatedRecords spec={history} id={id} identity={identity} /> : null}
        </div>
        {event.photos_link ? (
          <a
            href={String(event.photos_link)}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 text-sm font-medium underline underline-offset-2"
          >
            Photos <ExternalLink className="h-3.5 w-3.5" />
          </a>
        ) : null}
      </div>
    );
  }

  const where = [event.venue, event.town].filter(Boolean).join(', ');
  const hours = showHours(event.starts_at, event.ends_at);

  return (
    <div className="mx-auto max-w-7xl space-y-6 pb-24">
      <div className="rounded-2xl border border-border/40 bg-card p-5 sm:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0 space-y-2">
            <Badge variant="secondary">{event.kind_display}</Badge>
            <h1 className="text-2xl font-bold tracking-tight">{event.name}</h1>
            <ul className="flex flex-wrap gap-x-5 gap-y-1.5 text-sm text-muted-foreground">
              <li className="flex items-center gap-1.5">
                <CalendarDays className="h-4 w-4" aria-hidden="true" />
                {event.starts_on ? (
                  <span>
                    {showDays(event.starts_on, event.ends_on)}
                    {hours ? `, ${hours}` : ''}
                  </span>
                ) : (
                  'No date yet'
                )}
              </li>
              {where ? (
                <li className="flex items-center gap-1.5">
                  <MapPin className="h-4 w-4" aria-hidden="true" /> {where}
                </li>
              ) : null}
              {event.lead_name ? (
                <li className="flex items-center gap-1.5">
                  <UserRound className="h-4 w-4" aria-hidden="true" /> {String(event.lead_name)}
                </li>
              ) : null}
            </ul>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <ExportMenu href={exportHref} label={event.name} />
            {editable ? (
              <Button variant="outline" asChild>
                <Link href={`/admin/events/${id}/edit`}>
                  <Pencil /> Edit
                </Link>
              </Button>
            ) : null}
          </div>
        </div>
        <div className="mt-6">
          <StageBar id={event.id} stage={event.stage} leftToDo={summary.left_to_do} canChange={editable} />
        </div>
      </div>

      <div className="rounded-2xl border border-border/40 bg-card">
        <nav aria-label="Parts of this event" className="overflow-x-auto border-b border-border/40 px-3 sm:px-6">
          <ul className="flex gap-1">
            {tabs.map((t) => (
              <li key={t.key} className="shrink-0">
                <Link
                  href={here(t.key)}
                  scroll={false}
                  aria-current={t.key === tab ? 'page' : undefined}
                  className={cn(
                    'block whitespace-nowrap px-3 py-3.5 text-sm font-medium transition-colors',
                    t.key === tab
                      ? 'text-foreground shadow-[inset_0_-2px_0_hsl(var(--accent))]'
                      : 'text-muted-foreground hover:text-foreground'
                  )}
                >
                  {t.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
        {/* Keyed, so a sheet half typed on one tab is not carried to the next. */}
        <div key={tab} className="p-5 sm:p-8">
          {body}
        </div>
      </div>
    </div>
  );
}
