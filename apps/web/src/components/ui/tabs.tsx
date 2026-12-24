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
        "flex items-center gap-1 overflow-x-auto border-b border-[var(--absquare-border-default)]",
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
              "inline-flex min-h-[40px] shrink-0 items-center gap-2 border-b-2 px-3.5 text-[13px] font-medium transition-colors",
              active
                ? "border-[var(--absquare-brand)] text-[var(--absquare-brand)]"
                : "border-transparent text-[var(--absquare-text-secondary)] hover:text-[var(--absquare-text-primary)]"
            )}
          >
            <span>{tab.label}</span>
            {typeof tab.count === "number" && (
              <span className="rounded-full bg-[var(--absquare-bg-subtle)] px-1.5 py-0.5 tabular-nums text-[11px] text-[var(--absquare-text-secondary)]">
                {tab.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}
