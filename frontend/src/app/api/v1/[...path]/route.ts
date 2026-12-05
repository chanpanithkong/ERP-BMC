import { NextRequest, NextResponse } from 'next/server';

export const dynamic = 'force-dynamic';

async function proxyRequest(
  req: NextRequest,
  context: { params: { path: string[] } }
) {
  const backendOrigin = process.env.BACKEND_INTERNAL_URL || 'http://127.0.0.1:8000';
  const { path } = context.params;
  const search = req.nextUrl.search || '';
  const targetUrl = `${backendOrigin}/api/v1/${path.join('/')}${search}`;

  const headers = new Headers();
  const forwardHeaders = [
    'authorization',
    'content-type',
    'cookie',
    'x-request-id',
    'idempotency-key',
    'x-company-id',
    'x-branch-id',
    'accept-language',
    'x-bakong-signature',
  ];
  for (const h of forwardHeaders) {
    const val = req.headers.get(h);
    if (val) headers.set(h, val);
  }
  if (!headers.has('x-request-id')) {
    headers.set('x-request-id', crypto.randomUUID());
  }

  const init: RequestInit = {
    method: req.method,
    headers,
    cache: 'no-store',
  };

  if (!['GET', 'HEAD'].includes(req.method)) {
    init.body = await req.arrayBuffer();
  }

  try {
    const upstream = await fetch(targetUrl, init);
    const respHeaders = new Headers();
    const copyHeaders = [
      'content-type',
      'content-disposition',
      'set-cookie',
      'x-request-id',
      'cache-control',
    ];
    for (const h of copyHeaders) {
      const val = upstream.headers.get(h);
      if (val) respHeaders.set(h, val);
    }

    const body = await upstream.arrayBuffer();
    return new NextResponse(body, {
      status: upstream.status,
      headers: respHeaders,
    });
  } catch (err) {
    return NextResponse.json(
      {
        success: false,
        error: {
          code: 'ERR_PROXY_UNREACHABLE',
          message: `Backend unreachable at ${backendOrigin}: ${err instanceof Error ? err.message : 'connection error'}`,
        },
      },
      { status: 502 }
    );
  }
}

export const GET = proxyRequest;
export const POST = proxyRequest;
export const PUT = proxyRequest;
export const PATCH = proxyRequest;
export const DELETE = proxyRequest;
