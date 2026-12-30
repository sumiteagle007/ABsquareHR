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
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[12px] font-medium",
        toneStyles[tone],
        className
      )}
    >
      <span className={cn("h-1.5 w-1.5 shrink-0 rounded-full", toneDot[tone])} aria-hidden="true" />
      <span className="whitespace-nowrap">{children}</span>
    </span>
  );
}
