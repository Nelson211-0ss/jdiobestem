import type { Metadata } from 'next';
import { socialMetadata } from '@/lib/social-metadata';

import MentorshipContent from '@/content/mentorship';
import { isSessionOver } from '@/content/mentorship-session';
import { getPageBlocks } from '@/lib/site-content';

/** Re-rendered every minute, so the session section changes over when it ends. */
export const revalidate = 60;

export const metadata: Metadata = socialMetadata({
  title: 'Mentorship',
  path: '/mentorship',
  card: 'mentorship',
  description: 'Mentorship pairs students in Uganda and South Sudan with educators, engineers, and graduates working in the fields they are aiming for.',
});

export default async function Page() {
  const blocks = await getPageBlocks('mentorship');
  return <MentorshipContent blocks={blocks} sessionOver={isSessionOver(Date.now())} />;
}
