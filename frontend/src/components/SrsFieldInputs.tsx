'use client';

import { useQueries } from '@tanstack/react-query';
import { Input, Select } from '@/components/ui/primitives';
import { apiFetch } from '@/lib/api';
import { SrsFieldDef } from '@/lib/srs-screens';

type RowObj = Record<string, unknown>;

function formatOptionLabel(row: RowObj, preferredKey?: string): string {
  if (preferredKey && row[preferredKey] != null) return String(row[preferredKey]);
  const code = row.code ?? row.sku ?? row.doc_no ?? row.emp_code ?? row.run_code ?? row.username ?? '';
  const name =
    row.name_en ?? row.full_name_en ?? row.legal_name_en ?? row.title ?? row.name ?? row.email ?? '';
  if (code && name && String(code) !== String(name)) return `${code} — ${name}`;
  return String(name || code || row.id || 'Item');
}

/** Fetch unique async lookup endpoints referenced by field configs. */
export function useSrsFieldOptions(fields: SrsFieldDef[]) {
  const endpoints = Array.from(
    new Set(fields.map((f) => f.optionsEndpoint).filter((x): x is string => Boolean(x)))
  );
  const queries = useQueries({
    queries: endpoints.map((ep) => ({
      queryKey: ['srs-lookup', ep],
      queryFn: () => apiFetch<RowObj[] | { items: RowObj[] }>(ep),
      staleTime: 60_000,
    })),
  });

  const byEndpoint: Record<string, RowObj[]> = {};
  endpoints.forEach((ep, idx) => {
    const raw = queries[idx]?.data;
    byEndpoint[ep] = Array.isArray(raw)
      ? raw
      : Array.isArray((raw as { items?: RowObj[] } | undefined)?.items)
        ? (raw as { items: RowObj[] }).items
        : [];
  });

  return (f: SrsFieldDef): Array<{ value: string; label: string }> => {
    if (f.options) return f.options;
    if (!f.optionsEndpoint) return [];
    const valKey = f.optionValue || 'id';
    const list = byEndpoint[f.optionsEndpoint] || [];
    return list
      .filter((r) => r[valKey] != null)
      .map((r) => ({
        value: String(r[valKey]),
        label: formatOptionLabel(r, f.optionLabel),
      }));
  };
}

/** Build typed API payload from SRS form state while omitting blank optional values. */
export function buildSrsPayload(
  fields: SrsFieldDef[],
  formState: Record<string, string>,
  rowVersion?: number
): Record<string, unknown> {
  const payload: Record<string, unknown> = {};
  for (const f of fields) {
    const raw = formState[f.key] ?? '';
    if (f.type === 'boolean') {
      payload[f.key] = raw === 'true' || raw === '1';
      continue;
    }
    if (raw === '' && !f.required) {
      continue;
    }
    if (f.type === 'number') {
      payload[f.key] = raw === '' ? 0 : Number(raw);
    } else {
      payload[f.key] = raw;
    }
  }
  if (rowVersion !== undefined) {
    payload.row_version = rowVersion;
  }
  return payload;
}

/** Initialize flat string state from field defaults or an existing record row. */
export function initSrsFormState(fields: SrsFieldDef[], row?: RowObj | null): Record<string, string> {
  const init: Record<string, string> = {};
  for (const f of fields) {
    if (row && row[f.key] !== undefined && row[f.key] !== null) {
      init[f.key] = String(row[f.key]);
    } else {
      init[f.key] = f.defaultValue ?? '';
    }
  }
  return init;
}

export function SrsFieldGrid({
  fields,
  locale,
  formState,
  onChange,
}: {
  fields: SrsFieldDef[];
  locale: string;
  formState: Record<string, string>;
  onChange: (key: string, val: string) => void;
}) {
  const getOptions = useSrsFieldOptions(fields);

  return (
    <>
      {fields.map((f) => {
        const opts = f.type === 'select' || f.optionsEndpoint ? getOptions(f) : [];
        return (
          <div key={f.key} className={`space-y-1 ${f.type === 'textarea' ? 'md:col-span-3' : ''}`}>
            <label className="text-xs font-medium text-muted-foreground">
              {locale === 'km' ? f.labelKm : f.labelEn}
              {f.required ? ' *' : ''}
            </label>
            {f.type === 'boolean' ? (
              <Select
                value={formState[f.key] || 'true'}
                onChange={(val) => onChange(f.key, val)}
                searchable={false}
                options={[
                  { value: 'true', label: locale === 'km' ? 'បាទ/ចាស (Yes)' : 'Yes (Active)' },
                  { value: 'false', label: locale === 'km' ? 'ទេ (No)' : 'No (Inactive)' },
                ]}
              />
            ) : f.type === 'select' || f.optionsEndpoint ? (
              <Select
                value={formState[f.key] || ''}
                onChange={(val) => onChange(f.key, val)}
                options={
                  f.required
                    ? opts
                    : [{ value: '', label: locale === 'km' ? '— ជ្រើសរើស —' : '— None / Select —' }, ...opts]
                }
              />
            ) : f.type === 'textarea' ? (
              <textarea
                rows={3}
                required={f.required}
                value={formState[f.key] ?? ''}
                onChange={(e) => onChange(f.key, e.target.value)}
                className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm shadow-xs focus:outline-none focus:ring-2 focus:ring-ring"
              />
            ) : (
              <Input
                type={
                  f.type === 'number'
                    ? 'number'
                    : f.type === 'date'
                      ? 'date'
                      : f.type === 'email'
                        ? 'email'
                        : f.type === 'password'
                          ? 'password'
                          : 'text'
                }
                step={f.type === 'number' ? 'any' : undefined}
                required={f.required}
                value={formState[f.key] ?? ''}
                onChange={(e) => onChange(f.key, e.target.value)}
              />
            )}
          </div>
        );
      })}
    </>
  );
}
