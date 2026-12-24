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
        "flex flex-col items-center justify-center rounded-xl border border-dashed border-[var(--absquare-border-default)] bg-[var(--absquare-bg-surface)] px-6 py-10 text-center",
        className
      )}
    >
      <span className="mb-3 inline-flex h-11 w-11 items-center justify-center rounded-full bg-[var(--absquare-bg-subtle)] text-[var(--absquare-text-secondary)]">
        {icon ?? <Tray size={20} weight="duotone" aria-hidden="true" />}
      </span>
      <p className="text-[15px] font-semibold text-[var(--absquare-text-primary)]">{title}</p>
      <p className="mt-1 max-w-md text-[13px] text-[var(--absquare-text-secondary)]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
