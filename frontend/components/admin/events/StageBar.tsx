'use client';

import { useRouter } from 'next/navigation';
import { useState } from 'react';
import { Ban, Check, Loader2 } from 'lucide-react';

import { Button } from '@/components/ui/button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog';
import { cn } from '@/lib/utils';
import { EVENT_STAGE_OPTIONS } from '@/lib/admin/resources';
import { send } from '@/lib/admin/events';

/** Cancelled is not a step on the way to anything, so it is not drawn as one. */
const STEPS = EVENT_STAGE_OPTIONS.filter((s) => s.value !== 'cancelled');

/**
 * Where the event has got to, and the control that moves it.
 *
 * Any step can be pressed, forwards or back: a confirmed event does sometimes
 * lose its venue. The server refuses the ones that make no sense yet and says
 * why. Closing an event with things still missing asks first, and lists them.
 */
export default function StageBar({
  id,
  stage,
  leftToDo,
  canChange,
}: {
  id: number;
  stage: string;
  leftToDo: string[];
  canChange: boolean;
}) {
  const router = useRouter();
  const [moving, setMoving] = useState('');
  const [error, setError] = useState('');
  const [closing, setClosing] = useState(false);
  const cancelled = stage === 'cancelled';
  const at = STEPS.findIndex((s) => s.value === stage);

  const move = async (to: string) => {
    setClosing(false);
    setMoving(to);
    setError('');
    try {
      await send(`events/${id}`, 'PATCH', { stage: to });
      router.refresh();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setMoving('');
    }
  };

  const press = (to: string) => {
    if (to === stage) return;
    if (to === 'closed' && leftToDo.length) setClosing(true);
    else move(to);
  };

  return (
    <div>
      <ol className="grid grid-cols-3 gap-1.5 sm:grid-cols-6" aria-label="Stages">
        {STEPS.map((step, index) => {
          const current = index === at;
          const passed = !cancelled && index < at;
          return (
            <li key={step.value}>
              <button
                type="button"
                disabled={!canChange || Boolean(moving)}
                aria-current={current ? 'step' : undefined}
                onClick={() => press(step.value)}
                className={cn(
                  'flex h-11 w-full items-center justify-center gap-1.5 rounded-md px-2 text-sm font-medium transition-colors',
                  'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring',
                  current && 'bg-accent font-semibold text-accent-foreground',
                  passed && 'bg-primary/90 text-primary-foreground',
                  !current && !passed && 'bg-muted text-muted-foreground',
                  canChange && !current && (passed ? 'hover:bg-primary' : 'hover:bg-secondary hover:text-foreground'),
                  !canChange && 'cursor-default'
                )}
              >
                {moving === step.value ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : passed ? (
                  <Check className="h-4 w-4" aria-hidden="true" />
                ) : null}
                {step.label}
              </button>
            </li>
          );
        })}
      </ol>

      <div className="mt-2 flex min-h-8 flex-wrap items-center gap-3">
        {cancelled ? (
          <p className="flex items-center gap-1.5 text-sm font-medium text-destructive">
            <Ban className="h-4 w-4" /> This event was cancelled. Choose a stage to bring it back.
          </p>
        ) : null}
        {error ? (
          <p role="alert" className="text-sm font-medium text-destructive">
            {error}
          </p>
        ) : null}
        {/* An event that has been held cannot be called off. */}
        {canChange && ['idea', 'planning', 'confirmed'].includes(stage) ? (
          <button
            type="button"
            disabled={Boolean(moving)}
            onClick={() => move('cancelled')}
            className="ml-auto text-xs font-medium text-muted-foreground underline-offset-2 hover:text-foreground hover:underline"
          >
            Cancel this event
          </button>
        ) : null}
      </div>

      <Dialog open={closing} onOpenChange={setClosing}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Close it with these still open?</DialogTitle>
            <DialogDescription>
              Some events never need all of them, so this is yours to judge. It can be reopened.
            </DialogDescription>
          </DialogHeader>
          <ul className="list-disc space-y-1.5 pl-5 text-sm">
            {leftToDo.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
          <DialogFooter>
            <Button variant="ghost" onClick={() => setClosing(false)}>
              Not yet
            </Button>
            <Button onClick={() => move('closed')}>Close it anyway</Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
