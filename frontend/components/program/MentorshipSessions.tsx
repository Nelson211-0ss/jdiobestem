import { text } from '@/lib/blocks';
import Icon from '@/components/Icon';
import { Definitions, Figure, ProgramSection } from '@/components/program/Program';
import type { MentorshipSession, SessionPhoto } from '@/content/mentorship-sessions';

type T = (key: string, fallback: string) => string;

/**
 * The mentorship sessions, year by year: any still to come, then the most
 * recent in full, then earlier years folded under their year and theme.
 * Dashboard wording is keyed by year, such as `session.2026.record`.
 */
export default function MentorshipSessions({ blocks, upcoming, past }: {
  blocks: Record<string, string>;
  upcoming: MentorshipSession[];
  past: MentorshipSession[];
}) {
  const t: T = (key, fallback) => text(blocks, key, fallback);
  const email = t('sessions.email', 'info@jdiobestem.org');
  const [latest, ...earlier] = past;

  return (
    <ProgramSection
      id="sessions"
      wide
      title={t('sessions.title', 'Mentorship sessions, year by year')}
      intro={<p>{t('sessions.intro', 'Each year the Foundation brings mentors and mentees together for a session.')}</p>}
    >
      {upcoming.map((s) => <Session key={s.year} session={s} t={t} over={false} />)}
      {latest && <Session session={latest} t={t} over />}
      {earlier.length > 0 && (
        <div className="prog-years">
          <h3>{t('sessions.earlier', 'Earlier years')}</h3>
          {earlier.map((s) => (
            <details key={s.year}>
              <summary><strong>{s.year}</strong> <span>{t(`session.${s.year}.theme`, s.theme)}</span></summary>
              <Session session={s} t={t} over folded />
            </details>
          ))}
        </div>
      )}
      <div className="prog-prose">
        <p>
          {upcoming.length > 0
            ? t('sessions.contact', 'To say you are coming, or to ask a question first, write to us.')
            : t('sessions.contact.next', 'To ask about the next session, write to us.')}
        </p>
        <div className="prog-actions">
          <a href={`mailto:${email}?subject=${encodeURIComponent('Mentorship Session')}`} className="btn-primary">
            {t('sessions.action', 'Email the team')}
            <Icon name="arrow-right" className="h-4 w-4" />
          </a>
          <span>{email}</span>
        </div>
      </div>
    </ProgramSection>
  );
}

function Session({ session: s, t, over, folded = false }: { session: MentorshipSession; t: T; over: boolean; folded?: boolean }) {
  const k = `session.${s.year}`;
  return (
    <article id={`session-${s.year}`} className="prog-session">
      <div className="prog-session__about">
        <div>
          {/* A folded year already has its year and theme in the summary. */}
          {!folded && (
            <>
              <h3 className="prog-session__year">{s.year}</h3>
              {!over && <p className="prog-session__next">{t('sessions.upcoming', 'Coming up')}</p>}
              <p className="prog-quote">{t(`${k}.theme`, s.theme)}</p>
            </>
          )}
          <p className="prog-session__text">{over ? t(`${k}.record`, s.record) : t(`${k}.invitation`, s.invitation)}</p>
        </div>
        <Definitions
          items={[
            { term: t('sessions.date', 'Date'), detail: t(`${k}.date`, s.date) },
            { term: t('sessions.time', 'Time'), detail: t(`${k}.time`, s.time) },
            { term: t('sessions.place', 'Place'), detail: t(`${k}.place`, s.place) },
          ]}
        />
      </div>
      {over && s.photos && <Photos year={s.year} photos={s.photos} />}
    </article>
  );
}

function Photos({ year, photos }: { year: number; photos: SessionPhoto[] }) {
  const figure = (p: SessionPhoto) => (
    <Figure
      key={p.file}
      src={`/mentorship/session-${year}/${p.file}`}
      alt={p.alt}
      caption={p.caption}
      width={p.width}
      height={p.height}
      tall={p.shape === 'portrait'}
    />
  );
  const of = (shape: SessionPhoto['shape']) => photos.filter((p) => p.shape === shape);

  return (
    <div className="prog-gallery">
      {of('wide').map(figure)}
      {of('landscape').length > 0 && <div className="prog-gallery__row">{of('landscape').map(figure)}</div>}
      {of('portrait').length > 0 && <div className="prog-gallery__row prog-gallery__row--3">{of('portrait').map(figure)}</div>}
    </div>
  );
}
