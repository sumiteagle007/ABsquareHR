import * as React from "react";
import { cn } from "@/lib/utils";

export type BadgeTone = "success" | "warning" | "danger" | "info" | "neutral";

const toneStyles: Record<BadgeTone, string> = {
  success:
    "bg-[var(--absquare-success-bg)] text-[var(--absquare-success-fg)] border-[var(--absquare-success-border)]",
  warning:
    "bg-[var(--absquare-warning-bg)] text-[var(--absquare-warning-fg)] border-[var(--absquare-warning-border)]",
  danger:
    "bg-[var(--absquare-danger-bg)] text-[var(--absquare-danger-fg)] border-[var(--absquare-danger-border)]",
  info:
    "bg-[var(--absquare-info-bg)] text-[var(--absquare-info-fg)] border-[var(--absquare-info-border)]",
  neutral:
    "bg-[var(--absquare-bg-subtle)] text-[var(--absquare-text-secondary)] border-[var(--absquare-border-default)]",
};

const toneDot: Record<BadgeTone, string> = {
  success: "bg-[var(--absquare-success-fg)]",
  warning: "bg-[var(--absquare-warning-fg)]",
  danger: "bg-[var(--absquare-danger-fg)]",
  info: "bg-[var(--absquare-info-fg)]",
  neutral: "bg-[var(--absquare-text-muted)]",
};

export function StatusBadge({
  tone = "neutral",
  children,
  className,
}: {
  tone?: BadgeTone;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "type-caption inline-flex min-h-6 items-center gap-1 rounded-full border px-2 py-1",
        toneStyles[tone],
        className
      )}
    >
      <span className={cn("h-2 w-2 shrink-0 rounded-full", toneDot[tone])} aria-hidden="true" />
      <span>{children}</span>
    </span>
  );
}
