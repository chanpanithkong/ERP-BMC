import { NextResponse } from 'next/server';

export const dynamic = 'force-dynamic';

export async function GET() {
  return NextResponse.json({
    status: 'ok',
    service: 'sme-erp-frontend',
    timestamp: new Date().toISOString(),
  });
}
