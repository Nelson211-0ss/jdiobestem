'use client';

import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { Check, Loader2, Save } from 'lucide-react';

import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { cn } from '@/lib/utils';
import { send, type Choice } from '@/lib/admin/events';

export type EventField = {
  name: string;
  label: string;
  type: 'text' | 'textarea' | 'date' | 'select' | 'boolean';
  options?: Choice[];
  help?: string;
  wide?: boolean;
};

/**
 * A few of an event's own fields, edited in the place they belong.
 *
 * Who signed off the refunds is a question for the foot of the refund sheet,
 * and what to do differently is one for the end. Asked on the main form, both
 * sit empty for months above an event that has not happened.
 */
export default function EventFields({
  id,
  fields,
  values: given,
  canChange,
}: {
  id: number;
  fields: EventField[];
  values: Record<string, unknown>;
  canChange: boolean;
}) {
  const router = useRouter();
  const initial = Object.fromEntries(
    fields.map((f) => [f.name, f.type === 'boolean' ? Boolean(given[f.name]) : String(given[f.name] ?? '')])
  );
  const [stored, setStored] = useState(initial);
  const [values, setValues] = useState(initial);
  const [state, setState] = useState<'idle' | 'saving' | 'saved'>('idle');
  const [error, setError] = useState('');
  const changed = fields.filter((f) => values[f.name] !== stored[f.name]);

  const set = (name: string, value: string | boolean) => {
    setValues((prev) => ({ ...prev, [name]: value }));
    setState('idle');
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!changed.length) return;
    setState('saving');
    setError('');
    try {
      await send(
        `events/${id}`,
        'PATCH',
        Object.fromEntries(
          changed.map((f) => {
            const value = values[f.name];
            return [f.name, value === '' && (f.type === 'date' || f.type === 'select') ? null : value];
          })
        )
      );
      setStored(values);
      setState('saved');
      router.refresh();
    } catch (err) {
      setError((err as Error).message);
      setState('idle');
    }
  };

  return (
    <form onSubmit={save} className="grid gap-4 sm:grid-cols-2">
      {fields.map((field) => {
        const fieldId = `ef-${field.name}`;
        const value = values[field.name];
        const help = field.help ? (
          <p id={`${fieldId}-help`} className="text-xs text-muted-foreground">
            {field.help}
          </p>
        ) : null;
        const common = {
          id: fieldId,
          disabled: !canChange,
          'aria-describedby': field.help ? `${fieldId}-help` : undefined,
        };
        if (field.type === 'boolean') {
          return (
            <div key={field.name} className={cn('space-y-1.5 self-end pb-2', field.wide && 'sm:col-span-2')}>
              <label htmlFor={fieldId} className="flex items-center gap-2 text-sm font-medium">
                <Checkbox
                  {...common}
                  checked={Boolean(value)}
                  onCheckedChange={(c) => set(field.name, c === true)}
                />
                {field.label}
              </label>
              {help}
            </div>
          );
        }
        return (
          <div key={field.name} className={cn('space-y-1.5', field.wide && 'sm:col-span-2')}>
            <Label htmlFor={fieldId}>{field.label}</Label>
            {field.type === 'textarea' ? (
              <Textarea
                {...common}
                rows={4}
                value={String(value)}
                onChange={(e) => set(field.name, e.target.value)}
              />
            ) : field.type === 'select' ? (
              <select
                {...common}
                value={String(value)}
                onChange={(e) => set(field.name, e.target.value)}
                className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-50"
              >
                <option value="">Not recorded</option>
                {(field.options ?? []).map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </select>
            ) : (
              <Input
                {...common}
                className="h-10"
                type={field.type}
                value={String(value)}
                onChange={(e) => set(field.name, e.target.value)}
              />
            )}
            {help}
          </div>
        );
      })}

      {canChange ? (
        <div className="flex flex-wrap items-center gap-3 sm:col-span-2">
          <Button type="submit" disabled={state === 'saving' || !changed.length}>
            {state === 'saving' ? <Loader2 className="animate-spin" /> : <Save />} Save
          </Button>
          <p aria-live="polite" className="text-sm text-muted-foreground">
            {state === 'saved' && !changed.length ? (
              <span className="inline-flex items-center gap-1">
                <Check className="h-4 w-4" /> Saved
              </span>
            ) : null}
          </p>
          {error ? (
            <p role="alert" className="text-sm font-medium text-destructive">
              {error}
            </p>
          ) : null}
        </div>
      ) : null}
    </form>
  );
}
