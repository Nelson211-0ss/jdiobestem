import ResourceCreatePage from '../../[resource]/new/page';

export const dynamic = 'force-dynamic';

export const metadata = { title: 'New event' };

/**
 * The ordinary form. The file has to exist because the `events/` folder outranks
 * `[resource]/`, so without it `new` would be read as an event's id.
 */
export default function NewEventPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  return ResourceCreatePage({ params: Promise.resolve({ resource: 'events' }), searchParams });
}
