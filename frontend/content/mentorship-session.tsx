import { text } from '@/lib/blocks';
import Icon from '@/components/Icon';
import { Definitions, ProgramSection } from '@/components/program/Program';

/** When the session closes: 2:00 PM East Africa Time on 28 December 2026. */
const SESSION_ENDS = Date.parse('2026-12-28T14:00:00+03:00');

export const isSessionOver = (now: number) => now >= SESSION_ENDS;

/**
 * Mentorship Session 2026, on the mentorship page.
 *
 * An invitation until the session closes, a short record afterwards. The later
 * wording says when the session was planned for and nothing about how it went,
 * because nobody has written that down yet. When they have, it belongs in
 * `session.past.body`.
 */
export default function MentorshipSession({ blocks, over }: { blocks: Record<string, string>; over: boolean }) {
  const t = (key: string, fallback: string) => text(blocks, key, fallback);
  const email = t('session.email', 'info@jdiobestem.org');

  return (
    <ProgramSection
      id="session"
      title={t('session.title', 'Mentorship Session 2026')}
      intro={
        <p>
          {over
            ? t('session.past.intro', 'This session’s date has passed.')
            : t('session.intro', 'Mentors and mentees, you’re invited.')}
        </p>
      }
    >
      <p className="prog-quote">{t('session.theme', 'From Curiosity to Prototype: Solving Real Problems Around You')}</p>
      <div className="prog-prose">
        <p>
          {over
            ? t('session.past.body', 'The session was planned around one idea: start with a problem you can see near home, ask why it happens, and work towards something you can build and test.')
            : t('session.body', 'The theme is an idea to bring with you: start with a problem you can see near home, ask why it happens, and work towards something you can build and test.')}
        </p>
      </div>
      {/* Wrapped because .prog-defs resets its own top margin. */}
      <div>
        <Definitions
          items={[
            { term: t('session.date.term', 'Date'), detail: t('session.date', 'Monday 28 December 2026') },
            { term: t('session.time.term', 'Time'), detail: t('session.time', '9:00 AM to 2:00 PM, East Africa Time') },
            { term: t('session.place.term', 'Place'), detail: t('session.place', 'Royal Park Hotel, Jinja, Uganda') },
            { term: t('session.who.term', 'For'), detail: t('session.who', 'Mentors and mentees') },
          ]}
        />
      </div>
      <div className="prog-prose">
        <p>
          {over
            ? t('session.past.contact', 'To ask about the next session, write to us.')
            : t('session.contact', 'To say you are coming, or to ask a question first, write to us.')}
        </p>
        <div className="prog-actions">
          <a href={`mailto:${email}?subject=${encodeURIComponent('Mentorship Session')}`} className="btn-primary">
            {t('session.action', 'Email the team')}
            <Icon name="arrow-right" className="h-4 w-4" />
          </a>
          <span>{email}</span>
        </div>
      </div>
    </ProgramSection>
  );
}
