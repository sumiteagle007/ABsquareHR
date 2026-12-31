"use client";

import * as React from "react";
import { Tray } from "@phosphor-icons/react";
import { cn } from "@/lib/utils";

export function EmptyState({
  title,
  description,
  action,
  icon,
  className,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
  icon?: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "glass-1 flex flex-col items-center justify-center rounded-2xl border-dashed px-6 py-10 text-center",
        className
      )}
    >
      <span className="mb-4 inline-flex h-12 w-12 items-center justify-center rounded-full bg-[var(--surface-recessed)] text-[var(--text-secondary)]">
        {icon ?? <Tray size={24} aria-hidden="true" />}
      </span>
      <p className="type-heading text-[var(--text-primary)]">{title}</p>
      <p className="type-body mt-2 max-w-md text-[var(--text-secondary)]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
