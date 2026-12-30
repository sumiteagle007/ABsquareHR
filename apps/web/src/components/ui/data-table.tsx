"use client";

import * as React from "react";
import {
  columnFilteringFeature,
  columnVisibilityFeature,
  createFilteredRowModel,
  createSortedRowModel,
  globalFilteringFeature,
  rowSortingFeature,
  tableFeatures,
  useTable,
  type RowData,
} from "@tanstack/react-table";
import { parseAsString, useQueryState } from "nuqs";
import {
  ArrowDown,
  ArrowUp,
  Columns,
  DownloadSimple,
  MagnifyingGlass,
} from "@phosphor-icons/react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";

export interface DataColumn<T> {
  key: string;
  header: string;
  align?: "left" | "right";
  sortable?: boolean;
  defaultWidth?: number;
  render: (row: T) => React.ReactNode;
  sortValue?: (row: T) => string | number;
  searchValue?: (row: T) => string;
  exportValue?: (row: T) => string;
}

function nodeText(node: React.ReactNode): string {
  if (node == null || typeof node === "boolean") return "";
  if (typeof node === "string" || typeof node === "number") return String(node);
  if (Array.isArray(node)) return node.map(nodeText).filter(Boolean).join(" ");
  if (React.isValidElement(node)) {
    return nodeText((node.props as { children?: React.ReactNode }).children);
  }
  return "";
}

function rowExportText<T>(col: DataColumn<T>, row: T): string {
  if (col.exportValue) return col.exportValue(row);
  const rendered = nodeText(col.render(row)).trim();
  if (rendered) return rendered;
  if (col.sortValue) return String(col.sortValue(row));
  if (col.searchValue) return col.searchValue(row);
  return "";
}

const features = tableFeatures({
  columnFilteringFeature,
  columnVisibilityFeature,
  rowSortingFeature,
  globalFilteringFeature,
  sortedRowModel: createSortedRowModel(),
  filteredRowModel: createFilteredRowModel(),
});

function rowSearchText<T>(col: DataColumn<T>, row: T): string {
  if (col.searchValue) return col.searchValue(row);
  if (col.sortValue) return String(col.sortValue(row));
  try {
    return JSON.stringify(row);
  } catch {
    return "";
  }
}

function csvEscape(value: string): string {
  const neutralized = /^[=+\-@\t\r]/.test(value) ? `'${value}` : value;
  if (/[",\n]/.test(neutralized)) return `"${neutralized.replace(/"/g, '""')}"`;
  return neutralized;
}

export function DataTable<T>({
  columns,
  rows,
  rowKey,
  isLoading,
  emptyTitle,
  emptyDescription,
  emptyAction,
  onRowClick,
  page = 1,
  pageSize = 25,
  total,
  onPageChange,
  searchPlaceholder = "Search records",
  urlKey,
  exportName,
  hideSearch = false,
  filtered = false,
}: {
  columns: DataColumn<T>[];
  rows: T[];
  rowKey: (row: T) => string;
  isLoading?: boolean;
  emptyTitle: string;
  emptyDescription: string;
  emptyAction?: React.ReactNode;
  onRowClick?: (row: T) => void;
  page?: number;
  pageSize?: number;
  total?: number;
  onPageChange?: (nextPage: number) => void;
  searchPlaceholder?: string;
  urlKey?: string;
  exportName?: string;
  hideSearch?: boolean;
  filtered?: boolean;
}) {
  const [hiddenCols, setHiddenCols] = React.useState<Record<string, boolean>>({});
  const [colMenuOpen, setColMenuOpen] = React.useState(false);
  const [localQuery, setLocalQuery] = React.useState("");
  const [urlQuery, setUrlQuery] = useQueryState(urlKey ?? "__table_q", parseAsString);
  const query = urlKey ? (urlQuery ?? "") : localQuery;
  const setQuery = urlKey
    ? (value: string) => setUrlQuery(value || null)
    : setLocalQuery;
  const [density, setDensity] = React.useState<"comfortable" | "compact">("comfortable");
  const [widths, setWidths] = React.useState<Record<string, number>>({});

  const tableColumns = React.useMemo(
    () =>
      columns.map((col) => ({
        id: col.key,
        accessorFn: (row: RowData) => rowSearchText(col, row as T),
        header: col.header,
        enableSorting: Boolean(col.sortable && col.sortValue),
        sortingFn: (rowA: { original: RowData }, rowB: { original: RowData }) => {
          if (!col.sortValue) return 0;
          const av = col.sortValue(rowA.original as T);
          const bv = col.sortValue(rowB.original as T);
          if (av < bv) return -1;
          if (av > bv) return 1;
          return 0;
        },
        cell: ({ row }: { row: { original: RowData } }) => col.render(row.original as T),
      })),
    [columns]
  );

  const columnVisibility = React.useMemo(() => {
    const next: Record<string, boolean> = {};
    for (const col of columns) next[col.key] = !hiddenCols[col.key];
    return next;
  }, [columns, hiddenCols]);

  const table = useTable({
    features,
    columns: tableColumns,
    data: rows as RowData[],
    getRowId: (row) => rowKey(row as T),
    state: {
      columnVisibility,
      globalFilter: query,
    },
  });

  const visibleColumns = columns.filter((col) => !hiddenCols[col.key]);
  const modelRows = table.getRowModel().rows;
  const statusColumn = visibleColumns.find((col) => /status|state/i.test(col.header));
  const titleColumn = visibleColumns[0];
  const detailColumns = visibleColumns.filter(
    (col) => col.key !== titleColumn?.key && col.key !== statusColumn?.key
  );

  const startResize = (colKey: string, initialX: number, initialWidth: number) => {
    const onMove = (ev: MouseEvent) => {
      const next = Math.max(96, initialWidth + (ev.clientX - initialX));
      setWidths((prev) => ({ ...prev, [colKey]: next }));
    };
    const onUp = () => {
      window.removeEventListener("mousemove", onMove);
      window.removeEventListener("mouseup", onUp);
    };
    window.addEventListener("mousemove", onMove);
    window.addEventListener("mouseup", onUp);
  };

  const downloadCsv = () => {
    const exportColumns = visibleColumns.filter((col) => !/^actions?$/i.test(col.header));
    const header = exportColumns.map((col) => csvEscape(col.header)).join(",");
    const lines = modelRows.map((row) =>
      exportColumns
        .map((col) => csvEscape(rowExportText(col, row.original as T)))
        .join(",")
    );
    const blob = new Blob([[header, ...lines].join("\n")], { type: "text/csv;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${exportName ?? "records"}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const totalCount = query ? modelRows.length : (total ?? rows.length);
  const totalPages = Math.max(1, Math.ceil((total ?? rows.length) / pageSize));
  const cellPad = density === "compact" ? "px-3 py-1.5" : "px-4 py-2.5";
  const isFiltered = Boolean(query) || filtered;

  return (
    <div className="overflow-hidden rounded-xl border border-[var(--border-subtle)] bg-[var(--surface-card)] shadow-xs">
      <div className="flex flex-col gap-2 border-b border-[var(--border-subtle)] px-3 py-2.5 sm:flex-row sm:items-center sm:justify-between sm:px-4">
        {hideSearch ? (
          <div className="min-w-0 flex-1" />
        ) : (
          <label className="relative min-w-0 flex-1">
            <span className="sr-only">{searchPlaceholder}</span>
            <MagnifyingGlass
              size={14}
              className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-[var(--text-muted)]"
            />
            <input
              value={query}
              onChange={(event) => void setQuery(event.target.value)}
              placeholder={searchPlaceholder}
              className="h-9 w-full rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-canvas)] pl-8 pr-3 text-[13px] sm:max-w-xs"
            />
          </label>
        )}
        <div className="flex items-center justify-between gap-2 sm:justify-end">
          <span className="tabular-nums text-[12px] text-[var(--text-secondary)]">
            {totalCount} record{totalCount === 1 ? "" : "s"}
          </span>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setDensity((value) => (value === "compact" ? "comfortable" : "compact"))}
          >
            {density === "compact" ? "Comfortable" : "Compact"}
          </Button>
          <Button variant="ghost" size="sm" onClick={downloadCsv}>
            <DownloadSimple size={14} aria-hidden="true" />
            <span>CSV</span>
          </Button>
          <div className="relative">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setColMenuOpen((value) => !value)}
              aria-expanded={colMenuOpen}
            >
              <Columns size={14} aria-hidden="true" />
              <span>Columns</span>
            </Button>
            {colMenuOpen && (
              <div className="absolute right-0 z-20 mt-1 w-48 rounded-lg border border-[var(--border-subtle)] bg-[var(--surface-card)] p-2 shadow-md">
                {columns.map((col) => (
                  <label
                    key={col.key}
                    className="flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-[13px] hover:bg-[var(--surface-recessed)]"
                  >
                    <input
                      type="checkbox"
                      checked={!hiddenCols[col.key]}
                      onChange={() =>
                        setHiddenCols((prev) => ({ ...prev, [col.key]: !prev[col.key] }))
                      }
                    />
                    <span>{col.header}</span>
                  </label>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {isLoading ? (
        <div className="space-y-2 p-4">
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-full" />
        </div>
      ) : modelRows.length === 0 ? (
        <EmptyState
          title={isFiltered ? "No matching records" : emptyTitle}
          description={
            isFiltered
              ? "Try a different search or filter."
              : emptyDescription
          }
          action={isFiltered ? undefined : emptyAction}
          className="rounded-none border-0"
        />
      ) : (
        <>
          <div className="hidden max-h-[70vh] overflow-auto md:block">
            <table className="w-full border-collapse text-left text-[13px]">
              <thead className="sticky top-0 z-10 bg-[var(--surface-recessed)] text-[11px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
                {table.getHeaderGroups().map((group) => (
                  <tr key={group.id} className="border-b border-[var(--border-subtle)]">
                    {group.headers.map((header) => {
                      const col = columns.find((item) => item.key === header.column.id);
                      if (!col || hiddenCols[col.key]) return null;
                      const width = widths[col.key] ?? col.defaultWidth;
                      const sorted = header.column.getIsSorted();
                      return (
                        <th
                          key={header.id}
                          style={width ? { width: `${width}px`, minWidth: `${width}px` } : undefined}
                          className={cn("relative select-none", cellPad, col.align === "right" && "text-right")}
                        >
                          {col.sortable && col.sortValue ? (
                            <button
                              type="button"
                              onClick={header.column.getToggleSortingHandler()}
                              className="inline-flex items-center gap-1 hover:text-[var(--text-primary)]"
                            >
                              <span>{col.header}</span>
                              {sorted === "asc" ? (
                                <ArrowUp size={12} />
                              ) : sorted === "desc" ? (
                                <ArrowDown size={12} />
                              ) : null}
                            </button>
                          ) : (
                            col.header
                          )}
                          <span
                            role="separator"
                            aria-orientation="vertical"
                            onMouseDown={(event) => startResize(col.key, event.clientX, width ?? 150)}
                            className="absolute bottom-1 right-0 top-1 w-1.5 cursor-col-resize hover:bg-[var(--border-strong)]"
                          />
                        </th>
                      );
                    })}
                  </tr>
                ))}
              </thead>
              <tbody className="divide-y divide-[var(--border-subtle)]">
                {modelRows.map((row) => (
                  <tr
                    key={row.id}
                    onClick={onRowClick ? () => onRowClick(row.original as T) : undefined}
                    className={cn(
                      "transition-colors hover:bg-[var(--surface-recessed)]",
                      onRowClick && "cursor-pointer"
                    )}
                  >
                    {row.getVisibleCells().map((cell) => {
                      const col = columns.find((item) => item.key === cell.column.id);
                      return (
                        <td
                          key={cell.id}
                          className={cn(
                            cellPad,
                            "text-[var(--text-primary)]",
                            col?.align === "right" && "tabular-nums text-right"
                          )}
                        >
                          <table.FlexRender cell={cell} />
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <ul className="divide-y divide-[var(--border-subtle)] md:hidden">
            {modelRows.map((row) => (
              <li key={row.id}>
                <div
                  role={onRowClick ? "button" : undefined}
                  tabIndex={onRowClick ? 0 : undefined}
                  onClick={onRowClick ? () => onRowClick(row.original as T) : undefined}
                  onKeyDown={
                    onRowClick
                      ? (event) => {
                          if (event.key === "Enter" || event.key === " ") {
                            event.preventDefault();
                            onRowClick(row.original as T);
                          }
                        }
                      : undefined
                  }
                  className="flex min-h-[44px] w-full flex-col gap-2 px-4 py-3 text-left"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0 text-[14px] font-medium text-[var(--text-primary)]">
                      {titleColumn?.render(row.original as T)}
                    </div>
                    {statusColumn && <div className="shrink-0">{statusColumn.render(row.original as T)}</div>}
                  </div>
                  <dl className="grid grid-cols-2 gap-x-3 gap-y-1">
                    {detailColumns.slice(0, 3).map((col) => (
                      <div key={col.key} className="min-w-0">
                        <dt className="text-[11px] text-[var(--text-muted)]">{col.header}</dt>
                        <dd className="truncate text-[13px] text-[var(--text-secondary)]">
                          {col.render(row.original as T)}
                        </dd>
                      </div>
                    ))}
                  </dl>
                </div>
              </li>
            ))}
          </ul>
        </>
      )}

      {onPageChange && totalPages > 1 && (
        <div className="flex items-center justify-between border-t border-[var(--border-subtle)] px-4 py-2.5 text-[12px] text-[var(--text-secondary)]">
          <span className="tabular-nums">
            Page {page} of {totalPages}
          </span>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => onPageChange(page - 1)}>
              Previous
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={page >= totalPages}
              onClick={() => onPageChange(page + 1)}
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

export { DataTable as ResponsiveDataTable };
