import { notFound } from 'next/navigation';

import ResourceForm from '@/components/admin/ResourceForm';
import { FormShell } from '@/components/admin/Shell';
import { can, getIdentity, getOptionLists } from '@/lib/admin/api';
import { RESOURCE_BY_KEY, optionListsFor, withOptions } from '@/lib/admin/resources';

export const dynamic = 'force-dynamic';

export default async function ResourceCreatePage({
  params,
  searchParams,
}: {
  params: Promise<{ resource: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { resource: key } = await params;
  const base = RESOURCE_BY_KEY[key];
  if (!base || base.noCreate) notFound();

  const [identity, options] = await Promise.all([
    getIdentity(),
    getOptionLists(optionListsFor(base, 'fields')),
  ]);
  const resource = withOptions(base, options);
  if (!identity || !can(identity, key, 'add')) notFound();

  // `?student=12` starts the form with that filled in. Only fields the form
  // offers, so a stray query string cannot set anything else.
  const sp = await searchParams;
  const prefill: Record<string, string> = {};
  for (const field of resource.fields) {
    const value = sp[field.name];
    if (field.type !== 'readonly' && typeof value === 'string' && value) prefill[field.name] = value;
  }

  return (
    <FormShell
      title={resource.label}
    >
      <ResourceForm resource={resource} record={null} prefill={prefill} canChange canDelete={false} />
    </FormShell>
  );
}
