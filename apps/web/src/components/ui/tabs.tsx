"use client";

import * as React from "react";
import { cn } from "@/lib/utils";

export interface TabItem {
  id: string;
  label: string;
  count?: number;
}

export function Tabs({
  items,
  activeId,
  onChange,
  className,
}: {
  items: TabItem[];
  activeId: string;
  onChange: (id: string) => void;
  className?: string;
}) {
  return (
    <div
      role="tablist"
      className={cn(
        "flex items-center gap-2 overflow-x-auto border-b border-[var(--glass-1-border)]",
        className
      )}
    >
      {items.map((tab) => {
        const active = tab.id === activeId;
        return (
          <button
            key={tab.id}
            role="tab"
            type="button"
            aria-selected={active}
            onClick={() => onChange(tab.id)}
            className={cn(
              "type-body inline-flex min-h-12 shrink-0 items-center gap-2 border-b-2 px-4 font-medium transition-[color,border-color] duration-ui ease-ui md:min-h-10",
              active
                ? "border-[var(--accent)] text-[var(--text-primary)]"
                : "border-transparent text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            )}
          >
            <span>{tab.label}</span>
            {typeof tab.count === "number" && (
              <span className="type-caption rounded-full bg-[var(--surface-recessed)] px-2 py-1 tabular-nums text-[var(--text-secondary)]">
                {tab.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
