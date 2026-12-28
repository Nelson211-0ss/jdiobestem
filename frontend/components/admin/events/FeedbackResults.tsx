import Link from 'next/link';
import { Pencil } from 'lucide-react';

import type { EventSummary, Row, Tally } from '@/lib/admin/events';

/** What the forms add up to, and then the forms. */

function Answers({ title, rows, total }: { title: string; rows: Tally[]; total: number }) {
  return (
    <div>
      <h3 className="mb-2 text-sm font-semibold">{title}</h3>
      <dl className="space-y-1.5 text-sm">
        {rows.map((row) => (
          <div key={row.value} className="flex items-center gap-3">
            <dt className="w-28 shrink-0 text-muted-foreground">{row.label}</dt>
            <dd className="flex flex-1 items-center gap-2">
              <span className="h-2 flex-1 overflow-hidden rounded-full bg-muted">
                <span
                  className="block h-full rounded-full bg-primary"
                  style={{ width: total ? `${(row.count / total) * 100}%` : 0 }}
                />
              </span>
              <span className="w-6 text-right font-semibold tabular">{row.count}</span>
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

export function FeedbackTotals({ feedback }: { feedback: EventSummary['feedback'] }) {
  if (!feedback.count) return null;
  return (
    <div className="grid gap-8 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
      <div>
        <h3 className="mb-2 text-sm font-semibold">Average out of 5</h3>
        <dl className="space-y-2 text-sm">
          {feedback.ratings.map((r) => (
            <div key={r.name} className="flex items-center gap-3">
              <dt className="min-w-0 flex-1">
                {r.label}
                {r.answers < feedback.count ? (
                  <span className="block text-xs text-muted-foreground">
                    {r.answers} of {feedback.count} answered
                  </span>
                ) : null}
              </dt>
              <dd className="flex w-36 shrink-0 items-center gap-3 sm:w-60">
                <span className="h-2 flex-1 overflow-hidden rounded-full bg-muted">
                  <span
                    className="block h-full rounded-full bg-accent"
                    style={{ width: `${((r.average ?? 0) / 5) * 100}%` }}
                  />
                </span>
                <span className="w-8 text-right font-semibold tabular">
                  {r.average === null ? '\u2014' : r.average.toFixed(1)}
                </span>
              </dd>
            </div>
          ))}
        </dl>
      </div>
      <div className="space-y-6">
        <Answers title="Would come again" rows={feedback.come_again} total={feedback.count} />
        <Answers title="Would like to" rows={feedback.mentoring} total={feedback.count} />
      </div>
    </div>
  );
}

export function FeedbackForms({ rows, canEdit }: { rows: Row[]; canEdit: boolean }) {
  return (
    <ul className="space-y-3">
      {rows.map((row, index) => {
        const said = (
          [
            ['Most useful', row.most_useful],
            ['Do better', row.do_better],
            ['Problem to solve', row.problem_to_solve],
          ] as const
        ).filter(([, text]) => String(text ?? '').trim());
        const bits = [
          row.overall ? `Overall ${row.overall} of 5` : '',
          row.come_again ? `Come again: ${String(row.come_again_display).toLowerCase()}` : '',
          row.mentoring ? `Would like to: ${String(row.mentoring_display).toLowerCase()}` : '',
        ].filter(Boolean);
        const contact = [row.contact_name, row.contact_details].filter(Boolean).join(', ');
        return (
          <li key={row.id} className="rounded-xl border border-border/50 p-4 text-sm">
            <div className="flex items-start justify-between gap-3">
              <p>
                <span className="font-semibold">
                  {index + 1}. {String(row.role_display || 'Did not say')}
                </span>
                <span className="text-muted-foreground">{bits.length ? ` · ${bits.join(' · ')}` : ''}</span>
              </p>
              {canEdit ? (
                <Link
                  href={`/admin/event-feedback/${row.id}/edit`}
                  aria-label={`Edit form ${index + 1}`}
                  className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground"
                >
                  <Pencil className="h-4 w-4" />
                </Link>
              ) : null}
            </div>
            {said.length ? (
              <dl className="mt-2 space-y-1">
                {said.map(([label, text]) => (
                  <div key={label} className="sm:grid sm:grid-cols-[8rem_minmax(0,1fr)] sm:gap-3">
                    <dt className="text-muted-foreground">{label}</dt>
                    <dd className="whitespace-pre-wrap">{String(text)}</dd>
                  </div>
                ))}
              </dl>
            ) : null}
            {contact ? <p className="mt-2 font-medium">Asked to be contacted: {contact}</p> : null}
          </li>
        );
      })}
    </ul>
  );
}
