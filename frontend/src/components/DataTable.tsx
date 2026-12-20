'use client';

import {
  ColumnDef,
  flexRender,
  getCoreRowModel,
  getFilteredRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  SortingState,
  useReactTable,
} from '@tanstack/react-table';
import { ArrowDown, ArrowUp, ArrowUpDown, ChevronLeft, ChevronRight, Inbox, Search } from 'lucide-react';
import { useLocale, useTranslations } from 'next-intl';
import { useState } from 'react';
import { Button, Card, Input, Select, Tooltip } from '@/components/ui/primitives';
import { cn } from '@/lib/utils';

interface DataTableProps<TData> {
  columns: ColumnDef<TData, unknown>[];
  data: TData[];
  searchPlaceholder?: string;
}

export function DataTable<TData>({ columns, data, searchPlaceholder }: DataTableProps<TData>) {
  const tCommon = useTranslations('common');
  const isKm = useLocale() === 'km';
  const [sorting, setSorting] = useState<SortingState>([]);
  const [globalFilter, setGlobalFilter] = useState('');

  const table = useReactTable({
    data,
    columns,
    state: { sorting, globalFilter },
    onSortingChange: setSorting,
    onGlobalFilterChange: setGlobalFilter,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
  });

  const totalFiltered = table.getFilteredRowModel().rows.length;
  const pageIndex = table.getState().pagination.pageIndex;
  const pageSize = table.getState().pagination.pageSize;
  const startRow = totalFiltered === 0 ? 0 : pageIndex * pageSize + 1;
  const endRow = Math.min(totalFiltered, (pageIndex + 1) * pageSize);

  return (
    <Card className="overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border bg-muted/35 px-4 py-3">
        <div className="relative w-full max-w-xs">
          <Search className="pointer-events-none absolute top-1/2 left-3 size-3.5 -translate-y-1/2 text-muted-foreground" />
          <Input
            value={globalFilter ?? ''}
            onChange={(e) => setGlobalFilter(e.target.value)}
            placeholder={searchPlaceholder || tCommon('filterRecords')}
            className="h-9 pl-8 text-xs"
          />
        </div>
        <span className="text-xs text-muted-foreground tabular khmer-safe">
          <b className="font-semibold text-foreground">{totalFiltered === 0 ? '0' : `${startRow}–${endRow}`}</b> /{' '}
          <b className="font-semibold text-foreground">{totalFiltered}</b> {tCommon('records')}
        </span>
      </div>

      <div className="relative w-full overflow-x-auto scrollbar-thin">
        <table className="w-full caption-bottom text-sm">
          <thead className="sticky top-0 z-[1] border-b border-border bg-muted/50 backdrop-blur">
            {table.getHeaderGroups().map((hg) => (
              <tr key={hg.id}>
                {hg.headers.map((header) => {
                  const canSort = header.column.getCanSort();
                  const sorted = header.column.getIsSorted();
                  return (
                    <th
                      key={header.id}
                      aria-sort={sorted === 'asc' ? 'ascending' : sorted === 'desc' ? 'descending' : canSort ? 'none' : undefined}
                      onClick={canSort ? header.column.getToggleSortingHandler() : undefined}
                      className={cn(
                        'h-10 px-4 text-left align-middle text-xs font-medium tracking-wider whitespace-nowrap text-muted-foreground uppercase',
                        canSort && 'cursor-pointer select-none transition-colors hover:text-foreground'
                      )}
                    >
                      {canSort ? (
                        <Tooltip content={isKm ? 'ចុចដើម្បីតម្រៀបជួរឈរ' : 'Click to sort column'} side="top">
                          <span className="inline-flex items-center gap-1.5">
                            <span>{flexRender(header.column.columnDef.header, header.getContext())}</span>
                            {sorted === 'asc' ? (
                              <ArrowUp className="size-3.5 text-primary" />
                            ) : sorted === 'desc' ? (
                              <ArrowDown className="size-3.5 text-primary" />
                            ) : (
                              <ArrowUpDown className="size-3 text-muted-foreground/55" />
                            )}
                          </span>
                        </Tooltip>
                      ) : (
                        flexRender(header.column.columnDef.header, header.getContext())
                      )}
                    </th>
                  );
                })}
              </tr>
            ))}
          </thead>
          <tbody className="[&_tr:last-child]:border-0">
            {table.getRowModel().rows.length === 0 ? (
              <tr>
                <td colSpan={columns.length} className="px-4 py-12 text-center">
                  <div className="grid place-items-center gap-2 text-muted-foreground">
                    <span className="grid size-10 place-items-center rounded-full bg-muted">
                      <Inbox className="size-5" />
                    </span>
                    <p className="text-sm font-medium text-foreground">{tCommon('noRecords')}</p>
                  </div>
                </td>
              </tr>
            ) : (
              table.getRowModel().rows.map((row) => (
                <tr key={row.id} className="border-b border-border/60 transition-colors hover:bg-muted/35">
                  {row.getVisibleCells().map((cell) => (
                    <td key={cell.id} className="px-4 py-3 align-middle text-[13px]">
                      {flexRender(cell.column.columnDef.cell, cell.getContext())}
                    </td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border bg-muted/25 px-4 py-2.5 text-xs text-muted-foreground">
        <div className="flex items-center gap-3">
          <span className="tabular">
            {tCommon('page')} {pageIndex + 1} {tCommon('of')} {Math.max(1, table.getPageCount())}
          </span>
          <div className="hidden items-center gap-1.5 sm:flex">
            <span>{isKm ? 'ជួរ៖' : 'Rows:'}</span>
            <Select
              value={String(pageSize)}
              onChange={(val) => table.setPageSize(Number(val))}
              searchable={false}
              options={[
                { value: '10', label: '10' },
                { value: '25', label: '25' },
                { value: '50', label: '50' },
              ]}
              className="h-7 w-[68px] px-2 text-xs"
            />
          </div>
        </div>
        <div className="flex items-center gap-1.5">
          <Button
            variant="outline"
            size="sm"
            onClick={() => table.previousPage()}
            disabled={!table.getCanPreviousPage()}
          >
            <ChevronLeft className="size-3.5" /> {tCommon('prev')}
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => table.nextPage()}
            disabled={!table.getCanNextPage()}
          >
            {tCommon('next')} <ChevronRight className="size-3.5" />
          </Button>
        </div>
      </div>
    </Card>
  );
}
