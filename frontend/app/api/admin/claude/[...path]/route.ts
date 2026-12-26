import { NextResponse } from 'next/server';

import { api, ApiError } from '@/lib/admin/api';

/**
 * The Claude page's buttons, and agreeing to connect.
 *
 * A proxy, so the browser never holds the API token. Only the addresses those
 * pages use are passed on; the backend decides who may do what.
 */

export const dynamic = 'force-dynamic';

const UUID = '[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}';
const ALLOWED = new RegExp(
  `^(?:authorize|actions|connections/${UUID}/(?:actions|disconnect)|approvals/${UUID}/(?:approve|reject))$`
);

export async function POST(req: Request, { params }: { params: Promise<{ path: string[] }> }) {
  const path = (await params).path.join('/');
  if (!ALLOWED.test(path)) return NextResponse.json({ error: 'Not found.' }, { status: 404 });

  let body: unknown;
  try {
    body = await req.json();
  } catch {
    return NextResponse.json({ error: 'Invalid request.' }, { status: 400 });
  }

  try {
    return NextResponse.json(await api.post(`/connector/${path}/`, body));
  } catch (err) {
    if (err instanceof ApiError) {
      return NextResponse.json(err.body ?? { error: err.message }, { status: err.status });
    }
    return NextResponse.json({ error: 'The dashboard service is not responding.' }, { status: 502 });
  }
}
