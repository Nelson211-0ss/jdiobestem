'use client';

import { useRouter } from 'next/navigation';
import { useRef, useState } from 'react';
import { Loader2, Plus } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { cn } from '@/lib/utils';
import {
  COME_AGAIN_OPTIONS,
  FEEDBACK_RATINGS,
  FEEDBACK_ROLE_OPTIONS,
  MENTORING_OPTIONS,
} from '@/lib/admin/resources';
import { send, type Choice } from '@/lib/admin/events';

const SCALE = [
  { value: '1', label: 'Poor' },
  { value: '2', label: 'Fair' },
  { value: '3', label: 'Good' },
  { value: '4', label: 'Very good' },
  { value: '5', label: 'Excellent' },
];

const QUESTIONS = [
  { name: 'most_useful', label: 'What was the most useful thing you learned today?' },
  { name: 'do_better', label: 'What should we do better next time?' },
  { name: 'problem_to_solve', label: 'Which problem around you would you like to solve?' },
];

/** One tick out of a row of them. Pressing the ticked one takes it off again,
 *  because people do leave lines out and a radio button cannot be unpressed. */
function Pick({
  name,
  legend,
  options,
  value,
  onChange,
  compact,
}: {
  name: string;
  legend: string;
  options: Choice[];
  value: string;
  onChange: (value: string) => void;
  /** Shows the number, and keeps the word for the pointer and screen readers. */
  compact?: boolean;
}) {
  return (
    <fieldset className={cn(compact ? 'flex flex-wrap items-center justify-between gap-2' : 'space-y-1.5')}>
      <legend className={cn('text-sm font-medium', compact && 'float-left')}>{legend}</legend>
      <div className="flex flex-wrap gap-1.5">
        {options.map((o) => (
          <label
            key={o.value}
            title={compact ? o.label : undefined}
            className={cn(
              'cursor-pointer rounded-md px-3 py-1.5 text-sm transition-colors',
              'has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-ring',
              compact && 'min-w-10 text-center tabular',
              value === o.value
                ? 'bg-primary font-semibold text-primary-foreground'
                : 'bg-muted hover:bg-secondary'
            )}
          >
            <input
              type="checkbox"
              className="sr-only"
              name={`${name}-${o.value}`}
              checked={value === o.value}
              aria-label={compact ? `${legend}: ${o.value}, ${o.label}` : o.label}
              onChange={() => onChange(value === o.value ? '' : o.value)}
            />
            {compact ? o.value : o.label}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

/**
 * Typing in a stack of paper feedback forms, one after another.
 *
 * Laid out in the order of the form itself. Saving one clears it for the next
 * and goes back to the top.
 */
export default function FeedbackEntry({ event, entered }: { event: number; entered: number }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [values, setValues] = useState<Record<string, string>>({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [count, setCount] = useState(0);
  const top = useRef<HTMLFormElement>(null);

  const get = (name: string) => values[name] ?? '';
  const set = (name: string) => (value: string) => setValues((prev) => ({ ...prev, [name]: value }));

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError('');
    try {
      await send('event-feedback', 'POST', {
        event,
        ...Object.fromEntries(Object.entries(values).filter(([, value]) => value.trim() !== '')),
      });
      setValues({});
      setCount((n) => n + 1);
      top.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      router.refresh();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setSaving(false);
    }
  };

  if (!open) {
    return (
      <Button type="button" variant="accent" onClick={() => setOpen(true)}>
        <Plus /> Enter a feedback form
      </Button>
    );
  }

  return (
    <form ref={top} onSubmit={save} className="scroll-mt-28 space-y-5 rounded-2xl bg-muted/50 p-4 sm:p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="font-semibold">Form {entered + 1}</h3>
        <p aria-live="polite" className="text-sm text-muted-foreground">
          {count ? `${count} saved just now` : 'Leave out whatever they left out.'}
        </p>
      </div>

      <Pick name="role" legend="I am a" options={FEEDBACK_ROLE_OPTIONS} value={get('role')} onChange={set('role')} />

      <div className="space-y-2.5 rounded-xl bg-background p-4">
        {FEEDBACK_RATINGS.map((r) => (
          <Pick
            key={r.name}
            compact
            name={r.name}
            legend={r.label}
            options={SCALE}
            value={get(r.name)}
            onChange={set(r.name)}
          />
        ))}
        <p className="text-right text-xs text-muted-foreground">1 is poor, 5 is excellent</p>
      </div>

      {QUESTIONS.map((q) => (
        <div key={q.name} className="space-y-1.5">
          <Label htmlFor={`fb-${q.name}`}>{q.label}</Label>
          <Textarea
            id={`fb-${q.name}`}
            rows={2}
            className="bg-background"
            value={get(q.name)}
            onChange={(e) => set(q.name)(e.target.value)}
          />
        </div>
      ))}

      <div className="grid gap-5 sm:grid-cols-2">
        <Pick name="come_again" legend="I would come to another session" options={COME_AGAIN_OPTIONS} value={get('come_again')} onChange={set('come_again')} />
        <Pick name="mentoring" legend="I would like to" options={MENTORING_OPTIONS} value={get('mentoring')} onChange={set('mentoring')} />
      </div>

      <fieldset className="grid gap-3 sm:grid-cols-2">
        <legend className="mb-1.5 text-sm font-medium">
          Only if they wrote it: who they are and how to reach them
        </legend>
        <Input
          aria-label="Name"
          placeholder="Name"
          className="h-10 bg-background"
          value={get('contact_name')}
          onChange={(e) => set('contact_name')(e.target.value)}
        />
        <Input
          aria-label="Phone or email"
          placeholder="Phone or email"
          className="h-10 bg-background"
          value={get('contact_details')}
          onChange={(e) => set('contact_details')(e.target.value)}
        />
      </fieldset>

      {error ? (
        <p role="alert" className="text-sm font-medium text-destructive">
          {error}
        </p>
      ) : null}
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" disabled={saving}>
          {saving ? <Loader2 className="animate-spin" /> : <Plus />} Save and start the next
        </Button>
        <Button type="button" variant="ghost" onClick={() => setOpen(false)}>
          Done for now
        </Button>
      </div>
    </form>
  );
}
