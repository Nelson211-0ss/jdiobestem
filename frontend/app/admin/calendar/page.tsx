import Link from 'next/link';
import { notFound } from 'next/navigation';
import { ChevronLeft, ChevronRight, Plus } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { ListCard } from '@/components/admin/Shell';
import EventCalendar from '@/components/admin/events/EventCalendar';
import { api, can, getIdentity } from '@/lib/admin/api';
import { addDays, showDate, type CalendarData } from '@/lib/admin/events';

export const dynamic = 'force-dynamic';

export const metadata = { title: 'Calendar' };

/** The Monday on or before a date. */
function mondayOf(iso: string): string {
  const day = new Date(`${iso}T00:00:00Z`).getUTCDay();
  return addDays(iso, -((day + 6) % 7));
}

const monthBefore = (month: string) => addDays(`${month}-01`, -1).slice(0, 7);
const monthAfter = (month: string) => addDays(`${month}-28`, 4).slice(0, 7);

/**
 * Every event by month, with what is due for them.
 *
 * For staff only, like the rest of the dashboard: it shows ideas and events
 * nobody has announced. Nothing here reaches the public website.
 */
export default async function CalendarPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const identity = await getIdentity();
  if (!identity || !can(identity, 'events', 'view')) notFound();

  const sp = await searchParams;
  const asked =
    typeof sp.month === 'string' && /^20\d\d-(0[1-9]|1[0-2])$/.test(sp.month) ? sp.month : '';
  // Kampala's month, not the web server's, for the first hours of the 1st.
  const month =
    asked || new Date().toLocaleDateString('en-CA', { timeZone: 'Africa/Kampala' }).slice(0, 7);

  const first = `${month}-01`;
  const last = addDays(`${monthAfter(month)}-01`, -1);
  const from = mondayOf(first);
  const to = addDays(mondayOf(last), 6);
  const data = await api.get<CalendarData>(`/admin/events/calendar/?from=${from}&to=${to}`);

  const thisMonth = data.today.slice(0, 7);
  const canAdd = can(identity, 'events', 'add');

  return (
    <ListCard>
      <div className="flex flex-wrap items-center justify-between gap-3 pb-6">
        <h1 className="text-2xl font-bold tracking-tight">
          {showDate(first, { month: 'long', year: 'numeric' })}
        </h1>
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="outline" size="icon" asChild>
            <Link href={`/admin/calendar?month=${monthBefore(month)}`} aria-label="Previous month">
              <ChevronLeft />
            </Link>
          </Button>
          <Button variant="outline" asChild>
            <Link href="/admin/calendar" aria-current={month === thisMonth ? 'date' : undefined}>
              This month
            </Link>
          </Button>
          <Button variant="outline" size="icon" asChild>
            <Link href={`/admin/calendar?month=${monthAfter(month)}`} aria-label="Next month">
              <ChevronRight />
            </Link>
          </Button>
          {canAdd ? (
            <Button variant="accent" asChild>
              <Link href="/admin/events/new">
                <Plus /> New event
              </Link>
            </Button>
          ) : null}
        </div>
      </div>
      <EventCalendar data={data} month={month} canAdd={canAdd} />
    </ListCard>
  );
}
