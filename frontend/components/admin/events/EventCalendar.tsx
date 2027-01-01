import Link from 'next/link';
import { Circle, Plus } from 'lucide-react';

import { cn } from '@/lib/utils';
import {
  addDays, showDate, showHours,
  type CalendarData, type CalendarEvent, type CalendarTask,
} from '@/lib/admin/events';

const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

/** Firm, not settled, or over: the three things a colour can usefully say. */
function tone(stage: string): string {
  if (stage === 'cancelled') return 'bg-muted text-muted-foreground line-through';
  if (stage === 'idea' || stage === 'planning')
    return 'border border-dashed !border-[hsl(var(--tint-warn-line))] text-foreground';
  if (stage === 'closed' || stage === 'wrap_up') return 'bg-secondary text-secondary-foreground';
  return 'bg-accent font-semibold text-accent-foreground';
}

function EventChip({ event, starts }: { event: CalendarEvent; starts: boolean }) {
  return (
    <Link
      href={`/admin/events/${event.id}`}
      title={[event.name, event.stage_display, showHours(event.starts_at, event.ends_at), event.venue]
        .filter(Boolean)
        .join(' · ')}
      className={cn('line-clamp-2 rounded px-1.5 py-1 text-xs hover:brightness-95', tone(event.stage))}
    >
      {starts && event.starts_at ? <span className="tabular">{event.starts_at} </span> : null}
      {event.name}
    </Link>
  );
}

function TaskLine({ task, withEvent }: { task: CalendarTask; withEvent?: boolean }) {
  return (
    <Link
      href={`/admin/events/${task.event}?tab=checklist`}
      title={`${task.title} · ${task.event_name}${task.owner ? ` · ${task.owner}` : ''}`}
      className={cn(
        'flex items-start gap-1.5 text-xs text-muted-foreground hover:text-foreground',
        task.is_overdue && 'font-medium text-destructive'
      )}
    >
      <Circle className="mt-0.5 h-3 w-3 shrink-0" aria-hidden="true" />
      <span className={withEvent ? '' : 'truncate'}>
        {task.title}
        {withEvent ? <span className="text-muted-foreground"> · {task.event_name}</span> : null}
      </span>
    </Link>
  );
}

/** How many of a day's checklist items are listed before they are counted. */
const TASKS_SHOWN = 2;

/**
 * A month of squares on a wide screen, and a list of the days with something on
 * them on a narrow one: seven columns of a phone hold about three letters each.
 */
export default function EventCalendar({
  data,
  month,
  canAdd,
}: {
  data: CalendarData;
  month: string;
  canAdd: boolean;
}) {
  const days: string[] = [];
  for (let day = data.from; day <= data.to; day = addDays(day, 1)) days.push(day);

  const on = (day: string) => ({
    events: data.events.filter((e) => e.starts_on! <= day && day <= e.ends_on!),
    tasks: data.tasks.filter((t) => t.due === day),
  });
  const busy = days.filter((day) => {
    if (!day.startsWith(month)) return false;
    const { events, tasks } = on(day);
    return events.length || tasks.length;
  });

  return (
    <div className="space-y-8">
      <table className="hidden w-full table-fixed border-separate border-spacing-1 md:table">
        <thead>
          <tr>
            {WEEKDAYS.map((name) => (
              <th key={name} scope="col" className="px-2 pb-1 text-left text-xs font-medium text-muted-foreground">
                {name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {Array.from({ length: days.length / 7 }, (_, week) => (
            <tr key={days[week * 7]}>
              {days.slice(week * 7, week * 7 + 7).map((day) => {
                const { events, tasks } = on(day);
                const today = day === data.today;
                const outside = !day.startsWith(month);
                return (
                  <td
                    key={day}
                    className={cn(
                      'group/day h-28 rounded-lg bg-muted/50 p-1.5 align-top',
                      outside && 'bg-transparent opacity-60',
                      today && 'ring-2 ring-accent'
                    )}
                  >
                    <div className="mb-1 flex h-6 items-center justify-between px-0.5">
                      <time
                        dateTime={day}
                        aria-current={today ? 'date' : undefined}
                        className={cn('text-xs tabular', today ? 'font-bold' : 'text-muted-foreground')}
                      >
                        {Number(day.slice(8))}
                      </time>
                      {canAdd ? (
                        <Link
                          href={`/admin/events/new?starts_on=${day}`}
                          aria-label={`New event on ${showDate(day)}`}
                          className="rounded p-0.5 text-muted-foreground opacity-0 hover:bg-secondary focus-visible:opacity-100 group-hover/day:opacity-100"
                        >
                          <Plus className="h-3.5 w-3.5" />
                        </Link>
                      ) : null}
                    </div>
                    <div className="space-y-1">
                      {events.map((e) => (
                        <EventChip key={e.id} event={e} starts={e.starts_on === day} />
                      ))}
                      {tasks.slice(0, TASKS_SHOWN).map((t) => (
                        <TaskLine key={t.id} task={t} />
                      ))}
                      {tasks.length > TASKS_SHOWN ? (
                        <details className="text-xs text-muted-foreground">
                          <summary className="cursor-pointer list-none hover:text-foreground">
                            {tasks.length - TASKS_SHOWN} more to do
                          </summary>
                          <div className="mt-1 space-y-1">
                            {tasks.slice(TASKS_SHOWN).map((t) => (
                              <TaskLine key={t.id} task={t} />
                            ))}
                          </div>
                        </details>
                      ) : null}
                    </div>
                  </td>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>

      <ul className="space-y-4 md:hidden">
        {busy.length ? (
          busy.map((day) => {
            const { events, tasks } = on(day);
            return (
              <li key={day} className="grid grid-cols-[3.5rem_minmax(0,1fr)] gap-3">
                <p className={cn('text-sm', day === data.today && 'font-bold')}>
                  <span className="block text-xs text-muted-foreground">
                    {showDate(day, { weekday: 'short' })}
                  </span>
                  <span className="text-lg font-semibold tabular">{Number(day.slice(8))}</span>
                </p>
                <div className="space-y-1.5">
                  {events.map((e) => (
                    <Link
                      key={e.id}
                      href={`/admin/events/${e.id}`}
                      className={cn('block rounded-lg px-3 py-2 text-sm', tone(e.stage))}
                    >
                      {e.name}
                      <span className="block text-xs font-normal">
                        {[e.stage_display, showHours(e.starts_at, e.ends_at), e.venue].filter(Boolean).join(' · ')}
                      </span>
                    </Link>
                  ))}
                  {tasks.map((t) => (
                    <TaskLine key={t.id} task={t} withEvent />
                  ))}
                </div>
              </li>
            );
          })
        ) : (
          <li className="py-8 text-center text-sm text-muted-foreground">Nothing this month.</li>
        )}
      </ul>

      <ul className="flex flex-wrap gap-x-5 gap-y-2 text-xs text-muted-foreground" aria-label="What the colours mean">
        {(
          [
            ['planning', 'Not confirmed'],
            ['confirmed', 'Confirmed'],
            ['closed', 'Over'],
          ] as const
        ).map(([stage, label]) => (
          <li key={stage} className="flex items-center gap-1.5">
            <span className={cn('inline-block h-3 w-5 rounded', tone(stage))} aria-hidden="true" /> {label}
          </li>
        ))}
        <li className="flex items-center gap-1.5">
          <Circle className="h-3 w-3" aria-hidden="true" /> Due on a checklist
        </li>
      </ul>

      {data.undated.length ? (
        <section>
          <h2 className="mb-2 text-sm font-semibold">No date yet</h2>
          <ul className="flex flex-wrap gap-2">
            {data.undated.map((e) => (
              <li key={e.id}>
                <Link
                  href={`/admin/events/${e.id}`}
                  className={cn('inline-block rounded-md px-3 py-1.5 text-sm', tone(e.stage))}
                >
                  {e.name} <span className="text-xs text-muted-foreground">{e.stage_display}</span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
    </div>
  );
}
