export function getApiBase(): string {
  if (typeof window !== 'undefined') {
    // Always use same-origin /api/v1: proxied by Nginx on :80/:443 or Next.js rewrites on :3000
    return '/api/v1';
  }
  return process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000/api/v1';
}

export interface AuthUserSession {
  id: string;
  username: string;
  email: string;
  full_name_en: string;
  full_name_km: string;
  company_id: string;
  tenant_id?: string;
  assigned_branch_ids: string[];
  roles: string[];
  permissions: string[];
  confidential_scopes: string[];
  mfa_enabled?: boolean;
  mfa_enrollment_required?: boolean;
}

export function getStoredToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem('sme_erp_token');
}

export function getStoredUser(): AuthUserSession | null {
  if (typeof window === 'undefined') return null;
  const raw = localStorage.getItem('sme_erp_user');
  if (!raw) return null;
  try {
    return JSON.parse(raw) as AuthUserSession;
  } catch {
    return null;
  }
}

export function saveAuthSession(token: string, user: AuthUserSession): void {
  localStorage.setItem('sme_erp_token', token);
  localStorage.setItem('sme_erp_user', JSON.stringify(user));
}

export function clearAuthSession(): void {
  localStorage.removeItem('sme_erp_token');
  localStorage.removeItem('sme_erp_user');
}

export async function apiFetch<T = unknown>(
  path: string,
  options: RequestInit & { idempotencyKey?: string } = {}
): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (!headers.has('Content-Type') && !(options.body instanceof FormData)) {
    headers.set('Content-Type', 'application/json');
  }
  if (token) {
    headers.set('Authorization', `Bearer ${token}`);
  }
  if (options.idempotencyKey) {
    headers.set('Idempotency-Key', options.idempotencyKey);
  }
  const activeCompany = typeof window !== 'undefined' ? localStorage.getItem('sme_erp_company_id') : null;
  const activeBranch = typeof window !== 'undefined' ? localStorage.getItem('sme_erp_branch_id') : null;
  if (activeCompany) headers.set('X-Company-ID', activeCompany);
  if (activeBranch) headers.set('X-Branch-ID', activeBranch);

  const res = await fetch(`${getApiBase()}${path}`, {
    ...options,
    headers,
    credentials: 'include',
  });

  if (!res.ok) {
    let errBody: {
      message?: string;
      code?: string;
      error?: { code?: string; message?: string; message_km?: string };
    } = {};
    try {
      errBody = await res.json();
    } catch {
      errBody = { message: res.statusText };
    }
    const isKm = typeof window !== 'undefined' && window.location.pathname.startsWith('/km');
    const msg =
      (isKm && errBody.error?.message_km) ||
      errBody.error?.message ||
      errBody.message ||
      `API Error (${res.status})`;
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export function getExportUrl(reportId: string, fmt: 'pdf' | 'xlsx' | 'csv'): string {
  return `${getApiBase()}/reports/${reportId}/export?fmt=${fmt}`;
}

export function getTaxInvoicePdfUrl(invoiceId: string): string {
  return `${getApiBase()}/documents/tax-invoice/${invoiceId}/pdf`;
}

export async function downloadAuthenticatedFile(path: string, filename: string): Promise<void> {
  const token = getStoredToken();
  const headers = new Headers();
  if (token) headers.set('Authorization', `Bearer ${token}`);
  const activeCompany = typeof window !== 'undefined' ? localStorage.getItem('sme_erp_company_id') : null;
  const activeBranch = typeof window !== 'undefined' ? localStorage.getItem('sme_erp_branch_id') : null;
  if (activeCompany) headers.set('X-Company-ID', activeCompany);
  if (activeBranch) headers.set('X-Branch-ID', activeBranch);

  const res = await fetch(`${getApiBase()}${path}`, { headers, credentials: 'include' });
  if (!res.ok) {
    let msg = `Download failed (${res.status})`;
    try {
      const body = (await res.json()) as { error?: { message?: string }; message?: string };
      msg = body.error?.message || body.message || msg;
    } catch {
      // keep HTTP status fallback
    }
    throw new Error(msg);
  }
  const contentType = res.headers.get('content-type') || '';
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  if (contentType.includes('text/html') || contentType.includes('application/pdf')) {
    window.open(url, '_blank', 'noopener,noreferrer');
    setTimeout(() => URL.revokeObjectURL(url), 60_000);
    return;
  }
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
