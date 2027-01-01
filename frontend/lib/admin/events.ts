/** What the event pages share: the shape of the API's answer, and dates. */

export type Row = Record<string, unknown> & { id: number };
export type Choice = { value: string; label: string };

export type Tally = { value: string; label: string; count: number };

export type EventSummary = {
  people: {
    listed: number;
    attended: number;
    absent: number;
    unsigned: number;
    schools: number;
    by_role: { role: string; label: string; count: number }[];
  };
  /** Null for somebody who may not see refunds. */
  refunds: {
    count: number;
    total: string;
    totals: { currency: string; amount: string }[];
    unsigned: number;
    recorded: boolean;
    expense: { id: number; name: string; amount: string } | null;
    agrees: boolean | null;
  } | null;
  feedback: {
    count: number;
    ratings: { name: string; label: string; answers: number; average: number | null }[];
    come_again: Tally[];
    mentoring: Tally[];
  };
  costs: {
    total: string;
    over_budget: boolean;
    rows: {
      id: number;
      name: string;
      category: string;
      date: string;
      amount: string;
      approval: string;
    }[];
  } | null;
  left_to_do: string[];
};

export type EventRecord = Row & {
  name: string;
  stage: string;
  stage_display: string;
  kind_display: string;
  starts_on: string | null;
  ends_on: string | null;
  starts_at: string | null;
  ends_at: string | null;
  currency: string;
  summary: EventSummary;
};

export type CalendarEvent = {
  id: number;
  name: string;
  kind: string;
  kind_display: string;
  stage: string;
  stage_display: string;
  starts_on: string | null;
  ends_on: string | null;
  starts_at: string;
  ends_at: string;
  venue: string;
};

export type CalendarTask = {
  id: number;
  title: string;
  due: string;
  is_overdue: boolean;
  owner: string;
  event: number;
  event_name: string;
};

export type CalendarData = {
  from: string;
  to: string;
  today: string;
  events: CalendarEvent[];
  undated: CalendarEvent[];
  tasks: CalendarTask[];
};

/**
 * A stored date, written out.
 *
 * Read and written as UTC throughout. A date has no time zone, and letting the
 * reader's one in is how the 28th becomes the 27th on a laptop in Oklahoma.
 */
export function showDate(
  iso: string | null | undefined,
  options: Intl.DateTimeFormatOptions = { day: 'numeric', month: 'short', year: 'numeric' }
): string {
  if (!iso) return '';
  return new Date(`${iso.slice(0, 10)}T00:00:00Z`).toLocaleDateString('en-GB', {
    ...options,
    timeZone: 'UTC',
  });
}

export function addDays(iso: string, days: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + days);
  return d.toISOString().slice(0, 10);
}

/** `9:30 to 14:00`, or as much of it as is known. */
export function showHours(from?: string | null, to?: string | null): string {
  return [from, to]
    .filter(Boolean)
    .map((t) => String(t).slice(0, 5))
    .join(' to ');
}

/** `28 Dec 2026`, or `30 Dec 2026 to 2 Jan 2027`. */
export function showDays(from?: string | null, to?: string | null): string {
  if (!from) return '';
  return to && to !== from ? `${showDate(from)} to ${showDate(to)}` : showDate(from);
}

/** The first thing the API said was wrong, in its own words. */
export function firstError(body: unknown): string {
  if (body && typeof body === 'object') {
    for (const value of Object.values(body as Record<string, unknown>)) {
      const text = Array.isArray(value) ? value[0] : value;
      if (typeof text === 'string' && text) return text;
    }
  }
  return 'That could not be saved. Check the connection and try again.';
}

/** Write to one of the dashboard's own routes. Throws with words to show. */
export async function send(
  path: string,
  method: 'POST' | 'PATCH' | 'DELETE',
  body?: unknown
): Promise<Row> {
  let res: Response;
  try {
    res = await fetch(`/api/admin/${path}`, {
      method,
      headers: { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new Error(firstError(null));
  }
  const answer = await res.json().catch(() => null);
  if (!res.ok) throw new Error(firstError(answer));
  return answer as Row;
}
