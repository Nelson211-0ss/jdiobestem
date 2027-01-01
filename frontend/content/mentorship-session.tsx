import { text } from '@/lib/blocks';
import Icon from '@/components/Icon';
import { Definitions, Figure, ProgramSection } from '@/components/program/Program';

/** When the session closes: 2:00 PM East Africa Time on 28 December 2026. */
const SESSION_ENDS = Date.parse('2026-12-28T14:00:00+03:00');

export const isSessionOver = (now: number) => now >= SESSION_ENDS;

/**
 * Mentorship Session 2026, on the mentorship page.
 *
 * An invitation until the session closes, a short record with photographs
 * afterwards. The record says only what the photographs show, because nobody
 * has written up how the day went yet. When they have, it belongs in
 * `session.past.body`. Students are not named in captions or alt text.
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
            ? t('session.past.intro', 'Mentors and mentees met in Jinja on 28 December 2026. These photos are from the day.')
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
      {over && <SessionPhotos t={t} />}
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

const PHOTOS = '/mentorship/session-2026';

function SessionPhotos({ t }: { t: (key: string, fallback: string) => string }) {
  return (
    <div className="prog-gallery">
      <Figure
        src={`${PHOTOS}/group.webp`}
        width={2000}
        height={1093}
        alt="Mentors, mentees and guests standing together between two Jdiobe STEM Foundation banners"
        caption={t('session.photo.group', 'Mentors, mentees and guests at the session.')}
      />
      <div className="prog-gallery__row">
        <Figure
          src={`${PHOTOS}/audience.webp`}
          alt="Students in Mentorship Program 2026 T-shirts listening to a speaker, with notebooks open on the tables"
          caption={t('session.photo.audience', 'Listening to a speaker.')}
        />
        <Figure
          src={`${PHOTOS}/paper-planes.webp`}
          alt="Mentees in Mentorship Program 2026 T-shirts at a balcony rail, two of them holding paper planes"
          caption={t('session.photo.planes', 'Paper planes on the balcony.')}
        />
      </div>
      <div className="prog-gallery__row prog-gallery__row--3">
        <Figure
          tall
          src={`${PHOTOS}/muwanika-jdiobe.webp`}
          width={1000}
          height={1250}
          alt="Dr. Muwanika Jdiobe speaking beside a slide with his name and background"
          caption={t('session.photo.jdiobe', 'Dr. Muwanika Jdiobe, the Foundation’s founder, speaking at the session.')}
        />
        <Figure
          tall
          src={`${PHOTOS}/speaker.webp`}
          width={1000}
          height={1250}
          alt="A speaker in a blue blazer talking into a microphone beside a Foundation banner"
          caption={t('session.photo.speaker', 'One of the day’s speakers.')}
        />
        <Figure
          tall
          src={`${PHOTOS}/mentee-question.webp`}
          width={1000}
          height={1250}
          alt="A mentee standing to speak, with a pen in one hand and notes in the other"
          caption={t('session.photo.question', 'A mentee takes the floor.')}
        />
      </div>
    </div>
  );
}
