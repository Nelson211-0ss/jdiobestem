/**
 * The yearly mentorship sessions, one entry per year.
 *
 * To add a year, add an entry. Order does not matter: the page sorts by date.
 * A session reads as an invitation until `ends`, and as a record afterwards.
 * The newest record is shown in full and earlier years fold away beneath it.
 *
 * Photos go in public/mentorship/session-<year>/ as WebP, without camera or
 * location data, and appear once the session is over. This repository is
 * public, so a photo is public as soon as it is pushed. Students are not named
 * in captions or alt text.
 */

export type SessionPhoto = {
  /** File name inside the year's folder. */
  file: string;
  /** wide fills the row, landscape (3:2) sits two across, portrait (4:5) three across. */
  shape: 'wide' | 'landscape' | 'portrait';
  width: number;
  height: number;
  alt: string;
  caption?: string;
};

export type MentorshipSession = {
  year: number;
  /** When the session closes, with its time zone. */
  ends: string;
  theme: string;
  date: string;
  time: string;
  place: string;
  /** Shown before the session. */
  invitation: string;
  /** Shown after it. Say only what somebody has confirmed. */
  record: string;
  photos?: SessionPhoto[];
};

export const MENTORSHIP_SESSIONS: MentorshipSession[] = [
  {
    year: 2026,
    ends: '2026-12-28T14:00:00+03:00',
    theme: 'From Curiosity to Prototype: Solving Real Problems Around You',
    date: 'Monday 28 December 2026',
    time: '9:00 AM to 2:00 PM, East Africa Time',
    place: 'Royal Park Hotel, Jinja, Uganda',
    invitation: 'The theme is an idea to bring with you: start with a problem you can see near home, ask why it happens, and work towards something you can build and test.',
    record: 'The session was planned around one idea: start with a problem you can see near home, ask why it happens, and work towards something you can build and test.',
    photos: [
      { file: 'group.webp', shape: 'wide', width: 2000, height: 1093, alt: 'Mentors, mentees and guests standing together between two Jdiobe STEM Foundation banners', caption: 'Mentors, mentees and guests at the session.' },
      { file: 'audience.webp', shape: 'landscape', width: 1600, height: 1067, alt: 'Students in Mentorship Program 2026 T-shirts listening to a speaker, with notebooks open on the tables', caption: 'Listening to a speaker.' },
      { file: 'paper-planes.webp', shape: 'landscape', width: 1600, height: 1067, alt: 'Mentees in Mentorship Program 2026 T-shirts at a balcony rail, two of them holding paper planes', caption: 'Paper planes on the balcony.' },
      { file: 'muwanika-jdiobe.webp', shape: 'portrait', width: 1000, height: 1250, alt: 'Dr. Muwanika Jdiobe speaking beside a slide with his name and background', caption: 'Dr. Muwanika Jdiobe, the Foundation’s founder, speaking at the session.' },
      { file: 'speaker.webp', shape: 'portrait', width: 1000, height: 1250, alt: 'A speaker in a blue blazer talking into a microphone beside a Foundation banner', caption: 'One of the day’s speakers.' },
      { file: 'mentee-question.webp', shape: 'portrait', width: 1000, height: 1250, alt: 'A mentee standing to speak, with a pen in one hand and notes in the other', caption: 'A mentee takes the floor.' },
    ],
  },
];

/** Sessions still to come, soonest first, and those already held, newest first. */
export function splitSessions(now: number, sessions = MENTORSHIP_SESSIONS) {
  const at = (s: MentorshipSession) => Date.parse(s.ends);
  return {
    upcoming: sessions.filter((s) => at(s) > now).sort((a, b) => at(a) - at(b)),
    past: sessions.filter((s) => at(s) <= now).sort((a, b) => at(b) - at(a)),
  };
}
