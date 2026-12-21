"use client";

import * as React from "react";
import { ArrowDown, ArrowUp, Columns3 } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";

export interface DataColumn<T> {
  key: string;
  header: string;
  align?: "left" | "right";
  sortable?: boolean;
  defaultWidth?: number;
  render: (row: T) => React.ReactNode;
  sortValue?: (row: T) => string | number;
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
}) {
  const [hiddenCols, setHiddenCols] = React.useState<Record<string, boolean>>({});
  const [colMenuOpen, setColMenuOpen] = React.useState(false);
  const [sortState, setSortState] = React.useState<{ key: string; dir: "asc" | "desc" } | null>(
    null
  );
  const [widths, setWidths] = React.useState<Record<string, number>>({});

  const visibleColumns = React.useMemo(
    () => columns.filter((c) => !hiddenCols[c.key]),
    [columns, hiddenCols]
  );

  const sortedRows = React.useMemo(() => {
    if (!sortState) return rows;
    const col = columns.find((c) => c.key === sortState.key);
    if (!col || !col.sortValue) return rows;
    const getter = col.sortValue;
    return [...rows].sort((a, b) => {
      const av = getter(a);
      const bv = getter(b);
      if (av < bv) return sortState.dir === "asc" ? -1 : 1;
      if (av > bv) return sortState.dir === "asc" ? 1 : -1;
      return 0;
    });
  }, [rows, columns, sortState]);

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

  const totalCount = total ?? rows.length;
  const totalPages = Math.max(1, Math.ceil(totalCount / pageSize));

  return (
    <div className="overflow-hidden rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] shadow-xs">
      <div className="flex items-center justify-between border-b border-[var(--karya-border-default)] px-4 py-2.5">
        <span className="tabular-nums text-[12px] text-[var(--karya-text-secondary)]">
          {totalCount} record{totalCount === 1 ? "" : "s"}
        </span>
        <div className="relative">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => setColMenuOpen((v) => !v)}
            aria-expanded={colMenuOpen}
          >
            <Columns3 className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Columns</span>
          </Button>
          {colMenuOpen && (
            <div className="absolute right-0 z-20 mt-1 w-48 rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] p-2 shadow-md">
              {columns.map((col) => (
                <label
                  key={col.key}
                  className="flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 text-[13px] hover:bg-[var(--karya-bg-subtle)]"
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

      {isLoading ? (
        <div className="space-y-2 p-4">
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-full" />
          <Skeleton className="h-9 w-full" />
        </div>
      ) : sortedRows.length === 0 ? (
        <div className="flex flex-col items-center justify-center px-6 py-12 text-center">
          <p className="text-[15px] font-semibold text-[var(--karya-text-primary)]">{emptyTitle}</p>
          <p className="mt-1 max-w-md text-[13px] text-[var(--karya-text-secondary)]">
            {emptyDescription}
          </p>
          {emptyAction && <div className="mt-4">{emptyAction}</div>}
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-left text-[13px]">
            <thead className="sticky top-0 bg-[var(--karya-bg-subtle)] text-[11px] font-semibold uppercase tracking-wider text-[var(--karya-text-secondary)]">
              <tr className="border-b border-[var(--karya-border-default)]">
                {visibleColumns.map((col) => {
                  const isSorted = sortState?.key === col.key;
                  const width = widths[col.key] ?? col.defaultWidth;
                  return (
                    <th
                      key={col.key}
                      style={width ? { width: `${width}px`, minWidth: `${width}px` } : undefined}
                      className={cn(
                        "relative select-none px-4 py-2.5",
                        col.align === "right" && "text-right"
                      )}
                    >
                      {col.sortable && col.sortValue ? (
                        <button
                          type="button"
                          onClick={() =>
                            setSortState((prev) =>
                              prev?.key === col.key
                                ? { key: col.key, dir: prev.dir === "asc" ? "desc" : "asc" }
                                : { key: col.key, dir: "asc" }
                            )
                          }
                          className="inline-flex items-center gap-1 hover:text-[var(--karya-text-primary)]"
                        >
                          <span>{col.header}</span>
                          {isSorted &&
                            (sortState.dir === "asc" ? (
                              <ArrowUp className="h-3 w-3" />
                            ) : (
                              <ArrowDown className="h-3 w-3" />
                            ))}
                        </button>
                      ) : (
                        col.header
                      )}
                      <span
                        role="separator"
                        aria-orientation="vertical"
                        onMouseDown={(e) => startResize(col.key, e.clientX, width ?? 150)}
                        className="absolute right-0 top-1 bottom-1 w-1.5 cursor-col-resize hover:bg-[var(--karya-border-strong)]"
                      />
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--karya-border-default)]">
              {sortedRows.map((row) => (
                <tr
                  key={rowKey(row)}
                  onClick={onRowClick ? () => onRowClick(row) : undefined}
                  className={cn(
                    "transition-colors",
                    onRowClick && "cursor-pointer hover:bg-[var(--karya-bg-subtle)]"
                  )}
                >
                  {visibleColumns.map((col) => (
                    <td
                      key={col.key}
                      className={cn(
                        "px-4 py-2.5 text-[var(--karya-text-primary)]",
                        col.align === "right" && "tabular-nums text-right"
                      )}
                    >
                      {col.render(row)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {onPageChange && totalPages > 1 && (
        <div className="flex items-center justify-between border-t border-[var(--karya-border-default)] px-4 py-2.5 text-[12px] text-[var(--karya-text-secondary)]">
          <span className="tabular-nums">
            Page {page} of {totalPages}
          </span>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
            >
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
