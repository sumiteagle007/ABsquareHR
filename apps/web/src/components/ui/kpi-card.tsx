"use client";

import * as React from "react";
import Link from "next/link";
import { cn } from "@/lib/utils";
import { IconBadge, type IconDomain } from "@/components/ui/icon-badge";

export function KpiCard({
  label,
  value,
  hint,
  href,
  icon,
  domain = "core",
  sparkline,
  className,
}: {
  label: string;
  value: React.ReactNode;
  hint?: string;
  href?: string;
  icon: React.ReactNode;
  domain?: IconDomain;
  sparkline?: React.ReactNode;
  className?: string;
}) {
  const body = (
    <>
      <div className="flex items-start justify-between gap-3">
        <p className="text-[13px] font-medium text-[var(--absquare-text-secondary)]">{label}</p>
        <IconBadge domain={domain} size="kpi">
          {icon}
        </IconBadge>
      </div>
      <p className="absquare-kpi-value mt-3 text-[var(--absquare-text-primary)]">{value}</p>
      {hint && <p className="mt-1 text-[12px] text-[var(--absquare-text-muted)]">{hint}</p>}
      {sparkline && <div className="mt-3 h-10">{sparkline}</div>}
      {href && (
        <p className="mt-3 text-[12px] font-medium text-[var(--absquare-brand)]">Open →</p>
      )}
    </>
  );

  const classes = cn(
    "rounded-xl border border-[var(--absquare-border-default)] bg-[var(--absquare-bg-surface)] p-4 shadow-xs md:p-5",
    href && "transition-colors hover:border-[var(--absquare-brand)]",
    className
  );

  if (href) {
    return (
      <Link href={href} className={classes}>
        {body}
      </Link>
    );
  }
  return <section className={classes}>{body}</section>;
}
