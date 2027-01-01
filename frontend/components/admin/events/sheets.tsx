'use client';

import {
  ATTENDANCE_OPTIONS,
  EVENT_ROLE_OPTIONS,
  SESSION_STATUS_OPTIONS,
} from '@/lib/admin/resources';
import type { Choice, Row } from '@/lib/admin/events';
import Sheet, { type SheetColumn } from './Sheet';

/**
 * Each paper sheet, as columns.
 *
 * Client components of their own because a column can carry a function, and a
 * function cannot be handed over from a page rendered on the server.
 */

type Allowed = { canAdd: boolean; canChange: boolean; canDelete: boolean };
type Common = Allowed & { event: number; rows: Row[] };

const same = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase();

const now = () => {
  const d = new Date();
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
};

// ---------------------------------------------------------------- checklist

export function ChecklistSheet({
  event,
  rows,
  staff,
  phase,
  ...allowed
}: Common & { staff: Choice[]; phase: string }) {
  const columns: SheetColumn[] = [
    { name: 'is_done', label: 'Done', type: 'check', width: '3rem' },
    { name: 'title', label: 'What', required: true, long: true, width: 'minmax(0,1fr)', placeholder: 'Add something to do' },
    { name: 'owner', label: 'Who', type: 'select', options: staff, width: '11rem', placeholder: 'Nobody yet' },
    {
      name: 'due_on',
      label: 'Due',
      type: 'date',
      width: '10rem',
      // Shows the date worked out from the event's. Typing one fixes it, and
      // clearing it goes back to following the event.
      read: (row) => String(row.due ?? ''),
    },
    { name: 'notes', label: 'Notes', more: true },
  ];
  return (
    <Sheet
      {...allowed}
      resource="event-tasks"
      noun="checklist item"
      columns={columns}
      rows={rows}
      fixed={{ event, phase, order: 100 + rows.length }}
      empty="Nothing on this part of the list."
      dim={(row) => Boolean(row.is_done)}
    />
  );
}

// ---------------------------------------------------------------- programme

export function ProgrammeSheet({ event, rows, days, ...allowed }: Common & { days: Choice[] }) {
  const columns: SheetColumn[] = [
    { name: 'starts_at', label: 'From', type: 'time', width: '7rem' },
    { name: 'ends_at', label: 'To', type: 'time', width: '7rem' },
    { name: 'title', label: 'What', required: true, long: true, width: 'minmax(0,1.6fr)' },
    { name: 'speaker', label: 'Led by', width: 'minmax(0,1fr)' },
    {
      name: 'status', label: 'How it went', type: 'select', required: true,
      options: SESSION_STATUS_OPTIONS, width: '10.5rem',
    },
    { name: 'note', label: 'What changed', more: true, placeholder: 'e.g. who spoke instead' },
    // Only asked where there is more than one day to choose from.
    ...(days.length > 1
      ? [{ name: 'day', label: 'Day', type: 'select', options: days, more: true,
           write: (v) => ({ day: v || null }) } as SheetColumn]
      : []),
  ];
  return (
    <Sheet
      {...allowed}
      resource="event-sessions"
      noun="programme item"
      columns={columns}
      rows={rows}
      fixed={{ event }}
      defaults={{ status: 'planned' }}
      empty="No programme yet. Add the first item below."
      dim={(row) => row.status === 'skipped'}
    />
  );
}

// ---------------------------------------------------------------- people

export function PeopleSheet({
  event,
  rows,
  schools,
  students,
  mentees,
  mentors,
  happened,
  ...allowed
}: Common & {
  schools: Choice[];
  students: Choice[];
  mentees: Choice[];
  mentors: Choice[];
  /** Whether a new name was there, or is being invited. */
  happened: boolean;
}) {
  const link = (name: string, label: string, options: Choice[]): SheetColumn[] =>
    options.length
      ? [{ name, label, type: 'select', options, more: true, placeholder: 'Not linked' }]
      : [];

  const columns: SheetColumn[] = [
    { name: 'name', label: 'Name', required: true, width: 'minmax(0,1.3fr)' },
    { name: 'role', label: 'As', type: 'select', required: true, options: EVENT_ROLE_OPTIONS, width: '8rem' },
    {
      name: 'came_from',
      label: 'School or organisation',
      width: 'minmax(0,1.3fr)',
      suggest: schools.map((s) => s.label),
      read: (row) => String(row.came_from ?? ''),
      // A school on record is linked to; anything else is kept as written.
      write: (value) => {
        const text = String(value).trim();
        const school = schools.find((s) => same(s.label, text) || same(s.label.split(' \u2014 ')[0], text));
        return school
          ? { school: Number(school.value), organisation: '' }
          : { school: null, organisation: text };
      },
    },
    { name: 'status', label: 'Status', type: 'select', required: true, options: ATTENDANCE_OPTIONS, width: '7.5rem' },
    { name: 'time_in', label: 'Time in', type: 'time', width: '6.5rem' },
    { name: 'signed', label: 'Signed', type: 'check', width: '3.5rem' },
    { name: 'phone', label: 'Phone', more: true },
    { name: 'address', label: 'Address', more: true },
    { name: 'for_interview', label: 'Down to speak to the press', type: 'check', more: true },
    ...link('student', 'Bursary student', students),
    ...link('mentee', 'Mentee', mentees),
    ...link('mentor', 'Mentor', mentors),
    { name: 'notes', label: 'Notes', more: true },
  ];

  return (
    <Sheet
      {...allowed}
      resource="event-attendees"
      noun="person"
      columns={columns}
      rows={rows}
      fixed={{ event }}
      defaults={{ role: 'student', status: happened ? 'attended' : 'invited' }}
      empty={happened ? 'Nobody on the attendance list yet.' : 'Nobody invited yet.'}
      dim={(row) => row.status === 'absent'}
      action={(row) =>
        row.status === 'invited' || row.status === 'confirmed'
          ? { label: 'Arrived', change: { status: 'attended', time_in: now() } }
          : null
      }
    />
  );
}

// ---------------------------------------------------------------- refunds

export function RefundSheet({
  event,
  rows,
  people,
  currency,
  currencies,
  ...allowed
}: Common & { people: Row[]; currency: string; currencies: Choice[] }) {
  // Whoever is already on the sheet is not offered again. Being paid twice is
  // possible and can still be typed; being paid twice by accident is likelier.
  const paid = new Set(rows.map((r) => String(r.attendee ?? '')));
  const unpaid = people.filter((p) => p.status === 'attended' && !paid.has(String(p.id)));

  const columns: SheetColumn[] = [
    {
      name: 'name', label: 'Paid to', required: true, width: 'minmax(0,1fr)',
      suggest: unpaid.map((p) => String(p.name)),
    },
    { name: 'amount', label: 'Amount', type: 'money', required: true, width: '9rem', placeholder: '0' },
    { name: 'currency', label: 'Currency', type: 'select', required: Boolean(currency), options: currencies, width: '11rem' },
    { name: 'signed', label: 'Signed', type: 'check', width: '4rem' },
    { name: 'notes', label: 'Notes', more: true },
  ];
  return (
    <Sheet
      {...allowed}
      resource="event-refunds"
      noun="refund"
      columns={columns}
      rows={rows}
      fixed={{ event }}
      defaults={{ currency }}
      empty="No refunds on the sheet yet."
      // Tie the line to the attendance list when the name is on it once.
      prepare={(body) => {
        const matches = people.filter((p) => same(String(p.name), String(body.name ?? '')));
        return matches.length === 1 ? { ...body, attendee: matches[0].id } : body;
      }}
    />
  );
}
