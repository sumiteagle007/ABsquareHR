import * as React from "react";
import { AlertTriangle, CheckCircle2, Clock, Info, XCircle } from "lucide-react";
import { cn } from "@/lib/utils";

export type BadgeTone = "success" | "warning" | "danger" | "info" | "neutral";

const toneStyles: Record<BadgeTone, string> = {
  success:
    "bg-[var(--karya-success-bg)] text-[var(--karya-success-fg)] border-[var(--karya-success-border)]",
  warning:
    "bg-[var(--karya-warning-bg)] text-[var(--karya-warning-fg)] border-[var(--karya-warning-border)]",
  danger:
    "bg-[var(--karya-danger-bg)] text-[var(--karya-danger-fg)] border-[var(--karya-danger-border)]",
  info:
    "bg-[var(--karya-info-bg)] text-[var(--karya-info-fg)] border-[var(--karya-info-border)]",
  neutral:
    "bg-[var(--karya-bg-subtle)] text-[var(--karya-text-secondary)] border-[var(--karya-border-default)]",
};

const toneIcons: Record<BadgeTone, React.ComponentType<{ className?: string }>> = {
  success: CheckCircle2,
  warning: Clock,
  danger: XCircle,
  info: Info,
  neutral: AlertTriangle,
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
  const Icon = toneIcons[tone];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[12px] font-medium",
        toneStyles[tone],
        className
      )}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{children}</span>
    </span>
  );
}
