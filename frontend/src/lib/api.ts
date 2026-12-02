const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000/api/v1';

export interface AuthUserSession {
  id: string;
  username: string;
  email: string;
  full_name_en: string;
  full_name_km: string;
  company_id: string;
  assigned_branch_ids: string[];
  roles: string[];
  permissions: string[];
  confidential_scopes: string[];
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

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: 'include',
  });

  if (!res.ok) {
    let errBody: { message?: string; code?: string } = {};
    try {
      errBody = await res.json();
    } catch {
      errBody = { message: res.statusText };
    }
    throw new Error(errBody.message || `API Error (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export function getExportUrl(reportId: string, fmt: 'pdf' | 'xlsx' | 'csv'): string {
  return `${API_BASE}/reports/${reportId}/export?fmt=${fmt}`;
}
