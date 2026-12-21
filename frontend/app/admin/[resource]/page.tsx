import Link from 'next/link';
import { notFound } from 'next/navigation';
import { Plus } from 'lucide-react';

import { Button } from '@/components/ui/button';
import DataTable from '@/components/admin/DataTable';
import ExportMenu from '@/components/admin/ExportMenu';
import { ListCard, ListHeader } from '@/components/admin/Shell';
import StripeSyncButton from '@/components/admin/StripeSyncButton';
import { api, can, getIdentity, getOptionLists, type Page } from '@/lib/admin/api';
import { RESOURCE_BY_KEY, optionListsFor, withOptions } from '@/lib/admin/resources';

export const dynamic = 'force-dynamic';

const PAGE_SIZE = 25;

export async function generateMetadata({ params }: { params: Promise<{ resource: string }> }) {
  const { resource } = await params;
  return { title: RESOURCE_BY_KEY[resource]?.label ?? 'Dashboard' };
}

export default async function ResourceListPage({
  params,
  searchParams,
}: {
  params: Promise<{ resource: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { resource: key } = await params;
  const base = RESOURCE_BY_KEY[key];
  if (!base) notFound();

  const [identity, options] = await Promise.all([
    getIdentity(),
    getOptionLists(optionListsFor(base, 'filters')),
  ]);
  const resource = withOptions(base, options);
  if (!identity) return null;

  if (!can(identity, key, 'view')) {
    return (
      <div className="rounded-lg border bg-background p-8 text-center">
        <h1 className="text-lg font-semibold">Not available to your role</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          {identity.role_display} does not include access to {resource.label.toLowerCase()}.
        </p>
      </div>
    );
  }

  // Only forward the parameters this resource declares, so a stray query string
  // cannot become an unintended filter on the API.
  const sp = await searchParams;
  const query = new URLSearchParams();
  const page = Math.max(1, Number(sp.page ?? 1) || 1);
  query.set('page', String(page));
  if (typeof sp.search === 'string' && sp.search) query.set('search', sp.search);
  for (const filter of resource.filters ?? []) {
    const value = sp[filter.name];
    if (typeof value === 'string' && value) query.set(filter.name, value);
  }

  const data = await api.get<Page<Record<string, unknown>>>(`/admin/${key}/?${query.toString()}`);

  // The same filters, minus paging — an export is of the whole filtered set,
  // not of the page someone happens to be on. The columns travel too, so the
  // file carries the headings on screen rather than raw field names.
  const exportQuery = new URLSearchParams(query);
  exportQuery.delete('page');
  exportQuery.set('title', resource.label);
  exportQuery.set(
    'columns',
    resource.columns
      .filter((c) => c.name !== 'thumbnail')
      .map((c) => `${c.name}:${encodeURIComponent(c.label || c.name)}`)
      .join(',')
  );
  const exportHref = `/api/admin/${key}/export?${exportQuery.toString()}`;

  return (
    <ListCard>
      <ListHeader
        title={resource.label}
        actions={
          <div className="flex flex-wrap items-center gap-3">
            {/* Only the donations table has anywhere to pull from. */}
            {key === 'donations' && can(identity, key, 'add') ? <StripeSyncButton /> : null}
            <ExportMenu href={exportHref} label={resource.label} />
            {!resource.noCreate && can(identity, key, 'add') ? (
              <Button variant="accent" asChild>
                <Link href={`/admin/${key}/new`}>
                  <Plus /> New {resource.singular}
                </Link>
              </Button>
            ) : null}
          </div>
        }
      />

      <DataTable
        resource={resource}
        rows={data.results}
        count={data.count}
        page={page}
        pageSize={PAGE_SIZE}
        canEdit={!resource.readOnly && can(identity, key, 'change')}
      />
    </ListCard>
  );
}
