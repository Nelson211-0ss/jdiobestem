'use client';

import { useRouter } from 'next/navigation';
import { useEffect, useId, useRef, useState } from 'react';
import { ChevronDown, Loader2, Plus, Trash2 } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
import { cn } from '@/lib/utils';
import { groupWhileTyping } from '@/lib/format';
import { send, type Choice, type Row } from '@/lib/admin/events';

/**
 * One of an event's paper sheets, filled in where it is read.
 *
 * An attendance list is twenty short lines copied off paper, or typed at a door
 * with people waiting. A form per line, each its own page, is the wrong shape
 * for that: here every cell can be typed into and saves itself when it is left,
 * and the empty line at the foot adds the next one and is ready for another.
 *
 * On a narrow screen the same cells stack, a card to a line.
 */

export type SheetColumn = {
  name: string;
  label: string;
  type?: 'text' | 'time' | 'date' | 'select' | 'check' | 'money';
  options?: Choice[];
  /** What to offer while typing. Anything else can still be typed. */
  suggest?: string[];
  /** Its share of the row, as a grid track. */
  width?: string;
  required?: boolean;
  placeholder?: string;
  /** A sentence rather than a word or two, so the cell grows to show it all. */
  long?: boolean;
  /** Kept behind the arrow at the end of the line. */
  more?: boolean;
  /** What a cell shows, where that is not simply the stored value. */
  read?: (row: Row) => string | boolean;
  /** What typing into it saves, where that is not simply the one field. */
  write?: (value: string | boolean) => Record<string, unknown>;
};

type Values = Record<string, string | boolean>;

const CELL =
  // Filled rather than outlined: twenty lines of boxed cells read as a cage.
  // No border utilities, since admin.css gives every border the theme's colour.
  'h-9 w-full rounded-md bg-secondary/70 px-2.5 text-sm transition-colors hover:bg-secondary ' +
  'focus-visible:bg-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring';

function shown(column: SheetColumn, row: Row): string | boolean {
  if (column.read) return column.read(row);
  const raw = row[column.name];
  if (column.type === 'check') return Boolean(raw);
  if (raw === null || raw === undefined) return '';
  if (column.type === 'time') return String(raw).slice(0, 5);
  // 15000.00 is how it is stored, not how anybody writes it.
  if (column.type === 'money') return groupWhileTyping(String(raw).replace(/\.0+$/, ''));
  return String(raw);
}

function saved(column: SheetColumn, value: string | boolean): Record<string, unknown> {
  if (column.write) return column.write(value);
  if (typeof value === 'boolean') return { [column.name]: value };
  const text = value.trim();
  if (column.type === 'money') return { [column.name]: text.replace(/,/g, '') || null };
  if (text === '' && (column.type === 'time' || column.type === 'date')) return { [column.name]: null };
  // A list of records sends an id or nothing. A list of words sends a word.
  if (text === '' && column.type === 'select' && column.options?.every((o) => /^\d+$/.test(o.value)))
    return { [column.name]: null };
  return { [column.name]: text };
}

function Cell({
  column,
  value,
  label,
  disabled,
  refused = 0,
  onDraft,
  onCommit,
  onEnter,
}: {
  column: SheetColumn;
  value: string | boolean;
  /** Whose cell it is, for a screen reader: "Phone, Ada Example". */
  label: string;
  disabled?: boolean;
  /** Goes up each time the server turns a change to this line down. */
  refused?: number;
  /** Told of every keystroke; only the new line needs that. */
  onDraft?: (value: string | boolean) => void;
  /** Told when the cell is left with something different in it. */
  onCommit?: (value: string | boolean) => void;
  onEnter?: () => void;
}) {
  const [draft, setDraft] = useState(value);
  const listId = useId();
  // Follows the stored value, without wiping what is being typed when some
  // other cell's save redraws the sheet.
  useEffect(() => setDraft(value), [value]);
  // A box or a list goes back to what is stored, or it would show as saved.
  // Typing stays, so it can be put right rather than typed again.
  const picked = column.type === 'check' || column.type === 'select';
  useEffect(() => {
    if (refused && picked) setDraft(value);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refused]);

  const change = (next: string | boolean, commit = false) => {
    setDraft(next);
    onDraft?.(next);
    if (commit && next !== value) onCommit?.(next);
  };

  if (column.type === 'check') {
    return (
      <span className="flex h-9 items-center">
        <Checkbox
          aria-label={label}
          checked={Boolean(draft)}
          disabled={disabled}
          onCheckedChange={(c) => change(c === true, true)}
        />
      </span>
    );
  }

  if (column.type === 'select') {
    if (disabled) {
      const chosen = column.options?.find((o) => o.value === draft)?.label;
      return <span className="flex min-h-9 items-center text-sm">{chosen || '\u2014'}</span>;
    }
    return (
      // The browser's own list: on a phone it is far easier to hit than a drawn
      // one, and a sheet has dozens of them on screen at once.
      <select
        aria-label={label}
        value={String(draft)}
        onChange={(e) => change(e.target.value, true)}
        className={cn(CELL, 'cursor-pointer pr-1')}
      >
        {column.required ? null : <option value="">{column.placeholder ?? '\u2014'}</option>}
        {(column.options ?? []).map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    );
  }

  if (disabled) {
    return <span className="flex min-h-9 items-center break-words text-sm">{String(draft) || '\u2014'}</span>;
  }

  const leave = () => {
    if (draft === value || !onCommit) return;
    // Emptied by accident: put it back rather than save a blank name.
    if (column.required && !String(draft).trim()) setDraft(value);
    else onCommit(draft);
  };
  const press = (e: React.KeyboardEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    if (e.key === 'Escape') change(value);
    if (e.key !== 'Enter') return;
    e.preventDefault();
    if (onEnter) onEnter();
    else e.currentTarget.blur();
  };

  if (column.long) {
    return (
      // The hidden copy of the words sets the height; the box fills it.
      <span className="grid">
        <span
          aria-hidden="true"
          className="invisible col-start-1 row-start-1 min-h-9 whitespace-pre-wrap break-words px-2.5 py-2 text-sm"
        >
          {String(draft) + ' '}
        </span>
        <textarea
          aria-label={label}
          rows={1}
          placeholder={column.placeholder}
          value={String(draft)}
          onChange={(e) => change(e.target.value.replace(/\n/g, ' '))}
          onBlur={leave}
          onKeyDown={press}
          className={cn(CELL, 'col-start-1 row-start-1 h-full resize-none overflow-hidden py-2')}
        />
      </span>
    );
  }

  return (
    <>
      <input
        aria-label={label}
        type={column.type === 'time' || column.type === 'date' ? column.type : 'text'}
        inputMode={column.type === 'money' ? 'decimal' : undefined}
        list={column.suggest?.length ? listId : undefined}
        autoComplete="off"
        placeholder={column.placeholder}
        value={String(draft)}
        onChange={(e) =>
          change(column.type === 'money' ? groupWhileTyping(e.target.value) : e.target.value)
        }
        onBlur={leave}
        onKeyDown={press}
        className={cn(CELL, column.type === 'money' && 'text-right tabular')}
      />
      {column.suggest?.length ? (
        <datalist id={listId}>
          {column.suggest.map((s) => (
            <option key={s} value={s} />
          ))}
        </datalist>
      ) : null}
    </>
  );
}

export default function Sheet({
  resource,
  noun,
  columns,
  rows: given,
  fixed,
  defaults = {},
  empty,
  canAdd,
  canChange,
  canDelete,
  prepare,
  action,
  dim,
}: {
  resource: string;
  /** One line of it, in a word: "person", "refund". */
  noun: string;
  columns: SheetColumn[];
  rows: Row[];
  /** Sent with every new line: which event, which part of the list. */
  fixed: Record<string, unknown>;
  /** What the empty line starts with, and goes back to. */
  defaults?: Values;
  empty: string;
  canAdd: boolean;
  canChange: boolean;
  canDelete: boolean;
  /** A last look at a new line before it is sent. */
  prepare?: (body: Record<string, unknown>) => Record<string, unknown>;
  /** One press for the commonest change to a line, e.g. "Arrived". */
  action?: (row: Row) => { label: string; change: Record<string, unknown> } | null;
  /** Lines that are finished with. */
  dim?: (row: Row) => boolean;
}) {
  const router = useRouter();
  const [rows, setRows] = useState(given);
  const [draft, setDraft] = useState<Values>(defaults);
  const [adding, setAdding] = useState(false);
  const [busy, setBusy] = useState<number | null>(null);
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [open, setOpen] = useState<Set<string>>(new Set());
  const [removing, setRemoving] = useState<number | null>(null);
  const [refused, setRefused] = useState<Record<number, number>>({});
  // Remounts the empty line after each add, which is what clears it.
  const [round, setRound] = useState(0);
  const newLine = useRef<HTMLDivElement>(null);

  useEffect(() => setRows(given), [given]);
  useEffect(() => {
    if (round) newLine.current?.querySelector<HTMLElement>('input, select')?.focus();
  }, [round]);

  const main = columns.filter((c) => !c.more);
  const extra = columns.filter((c) => c.more);
  // The column for it goes once no line needs it, and the names get the room.
  const ticked = main.some((c) => c.type === 'check');
  const acting = Boolean(canChange && action && rows.some((row) => action(row)));
  const tracks = `${main.map((c) => c.width ?? 'minmax(0,1fr)').join(' ')} ${
    acting ? '5.5rem ' : ''
  }4.5rem`;

  const fail = (key: string, message: string) =>
    setErrors((prev) => {
      const next = { ...prev };
      if (message) next[key] = message;
      else delete next[key];
      return next;
    });

  const update = async (row: Row, change: Record<string, unknown>) => {
    setBusy(row.id);
    try {
      const fresh = await send(`${resource}/${row.id}`, 'PATCH', change);
      setRows((prev) => prev.map((r) => (r.id === row.id ? fresh : r)));
      fail(String(row.id), '');
      // The totals around the sheet are worked out by the server.
      router.refresh();
    } catch (err) {
      fail(String(row.id), (err as Error).message);
      setRefused((prev) => ({ ...prev, [row.id]: (prev[row.id] ?? 0) + 1 }));
    } finally {
      setBusy(null);
    }
  };

  const add = async () => {
    if (adding) return;
    const missing = columns.find((c) => c.required && !String(draft[c.name] ?? '').trim());
    if (missing) {
      fail('new', `${missing.label} is needed.`);
      return;
    }
    let body: Record<string, unknown> = { ...fixed };
    for (const column of columns) {
      const value = draft[column.name];
      // Left alone, so the server's own default applies.
      if (value === undefined || value === '') continue;
      body = { ...body, ...saved(column, value) };
    }
    if (prepare) body = prepare(body);
    setAdding(true);
    try {
      const fresh = await send(resource, 'POST', body);
      setRows((prev) => [...prev, fresh]);
      setDraft(defaults);
      setRound((n) => n + 1);
      fail('new', '');
      router.refresh();
    } catch (err) {
      fail('new', (err as Error).message);
    } finally {
      setAdding(false);
    }
  };

  const remove = async (row: Row) => {
    setBusy(row.id);
    try {
      await send(`${resource}/${row.id}`, 'DELETE');
      setRows((prev) => prev.filter((r) => r.id !== row.id));
      router.refresh();
    } catch (err) {
      fail(String(row.id), (err as Error).message);
    } finally {
      setBusy(null);
      setRemoving(null);
    }
  };

  const toggle = (key: string) =>
    setOpen((prev) => {
      const next = new Set(prev);
      if (!next.delete(key)) next.add(key);
      return next;
    });

  const labelled = (column: SheetColumn, cell: React.ReactNode, always = false) => (
    <div
      key={column.name}
      className={cn(
        'min-w-0',
        column.required && !column.type && 'col-span-2 xl:col-span-1',
        // Stacked, a tick shares the last row with the buttons, not one of its own.
        column.type === 'check' && !always && 'order-1 flex flex-row-reverse items-center justify-end gap-2 xl:order-none xl:block'
      )}
    >
      <span
        aria-hidden="true"
        className={cn(
          'block text-xs text-muted-foreground',
          !always && 'xl:hidden',
          (always || column.type !== 'check') && 'mb-1'
        )}
      >
        {column.label}
      </span>
      {cell}
    </div>
  );

  const arrow = (key: string, whose: string) =>
    extra.length ? (
      <button
        type="button"
        aria-expanded={open.has(key)}
        aria-label={`More about ${whose}`}
        title="More"
        onClick={() => toggle(key)}
        className="inline-flex h-9 w-8 items-center justify-center rounded-md text-muted-foreground hover:bg-muted hover:text-foreground"
      >
        <ChevronDown className={cn('h-4 w-4 transition-transform', open.has(key) && 'rotate-180')} />
      </button>
    ) : null;

  const line = 'grid grid-cols-2 items-start gap-x-3 gap-y-2 xl:gap-2 xl:[grid-template-columns:var(--tracks)]';
  const ends = cn('order-2 xl:order-none xl:col-span-1', !ticked && 'col-span-2');
  const panel = 'mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3';

  return (
    <div style={{ '--tracks': tracks } as React.CSSProperties}>
      {rows.length ? (
        <div aria-hidden="true" className={cn(line, 'hidden border-b border-border/50 px-2 pb-2 text-xs text-muted-foreground xl:grid')}>
          {main.map((c) => (
            <span key={c.name} className={cn(c.type === 'money' && 'text-right')}>
              {c.label}
            </span>
          ))}
        </div>
      ) : (
        <p className="pb-4 text-sm text-muted-foreground">{empty}</p>
      )}

      <ul className="space-y-3 xl:space-y-0 xl:divide-y xl:divide-border/40">
        {rows.map((row) => {
          const key = String(row.id);
          const whose = String(row.name ?? row.title ?? noun);
          const act = acting ? action!(row) : null;
          return (
            <li
              key={key}
              aria-busy={busy === row.id}
              className={cn(
                'rounded-xl border border-border/50 p-3 xl:rounded-none xl:border-0 xl:px-2 xl:py-1.5',
                dim?.(row) && 'opacity-60'
              )}
            >
              <div className={line}>
                {main.map((column) =>
                  labelled(
                    column,
                    <Cell
                      column={column}
                      value={shown(column, row)}
                      label={`${column.label}, ${whose}`}
                      disabled={!canChange}
                      refused={refused[row.id]}
                      onCommit={(value) => update(row, saved(column, value))}
                    />
                  )
                )}
                {acting ? (
                  <div className={cn('col-span-2 flex items-center xl:col-span-1', !act && 'hidden xl:flex')}>
                    {act ? (
                      <Button
                        type="button"
                        size="sm"
                        variant="outline"
                        className="h-9 w-full"
                        disabled={busy === row.id}
                        onClick={() => update(row, act.change)}
                      >
                        {act.label}
                      </Button>
                    ) : null}
                  </div>
                ) : null}
                <div className={cn(ends, 'flex items-center justify-end')}>
                  {busy === row.id ? <Loader2 className="mr-1 h-4 w-4 animate-spin text-muted-foreground" /> : null}
                  {arrow(key, whose)}
                  {canDelete ? (
                    <button
                      type="button"
                      aria-label={`Remove ${whose}`}
                      title="Remove"
                      onClick={() => setRemoving(removing === row.id ? null : row.id)}
                      className="inline-flex h-9 w-8 items-center justify-center rounded-md text-muted-foreground hover:bg-muted hover:text-destructive"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  ) : null}
                </div>
              </div>

              {open.has(key) ? (
                <div className={panel}>
                  {extra.map((column) =>
                    labelled(
                      column,
                      <Cell
                        column={column}
                        value={shown(column, row)}
                        label={`${column.label}, ${whose}`}
                        disabled={!canChange}
                        refused={refused[row.id]}
                        onCommit={(value) => update(row, saved(column, value))}
                      />,
                      true
                    )
                  )}
                </div>
              ) : null}

              {removing === row.id ? (
                <p className="mt-2 flex flex-wrap items-center gap-2 text-sm">
                  Remove {whose} for good?
                  <Button type="button" size="sm" variant="destructive" onClick={() => remove(row)}>
                    Remove
                  </Button>
                  <Button type="button" size="sm" variant="ghost" onClick={() => setRemoving(null)}>
                    Keep
                  </Button>
                </p>
              ) : null}
              {errors[key] ? (
                <p role="alert" className="mt-1.5 text-xs font-medium text-destructive">
                  {errors[key]}
                </p>
              ) : null}
            </li>
          );
        })}
      </ul>

      {canAdd ? (
        <div
          ref={newLine}
          key={round}
          role="group"
          aria-label={`Add a ${noun}`}
          className="mt-3 rounded-xl bg-muted/50 p-3 xl:px-2 xl:py-2"
        >
          <div className={line}>
            {main.map((column) =>
              labelled(
                column,
                <Cell
                  column={{ ...column, placeholder: column.placeholder ?? (column.required ? `Add a ${noun}` : undefined) }}
                  value={defaults[column.name] ?? (column.type === 'check' ? false : '')}
                  label={`${column.label}, new ${noun}`}
                  onDraft={(value) => setDraft((prev) => ({ ...prev, [column.name]: value }))}
                  onEnter={add}
                />
              )
            )}
            {acting ? <span className="hidden xl:block" /> : null}
            <div className={cn(ends, 'flex items-center justify-end gap-1')}>
              {arrow('new', `the new ${noun}`)}
              <Button
                type="button"
                size="icon"
                variant="accent"
                aria-label={`Add this ${noun}`}
                disabled={adding}
                onClick={add}
              >
                {adding ? <Loader2 className="animate-spin" /> : <Plus />}
              </Button>
            </div>
          </div>
          {open.has('new') ? (
            <div className={panel}>
              {extra.map((column) =>
                labelled(
                  column,
                  <Cell
                    column={column}
                    value={defaults[column.name] ?? (column.type === 'check' ? false : '')}
                    label={`${column.label}, new ${noun}`}
                    onDraft={(value) => setDraft((prev) => ({ ...prev, [column.name]: value }))}
                    onEnter={add}
                  />,
                  true
                )
              )}
            </div>
          ) : null}
          {errors.new ? (
            <p role="alert" className="mt-1.5 text-xs font-medium text-destructive">
              {errors.new}
            </p>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
