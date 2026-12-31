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
      <div className="flex items-start justify-between gap-2">
        <p className="type-caption text-[var(--text-secondary)]">{label}</p>
        <IconBadge domain={domain} size="kpi">
          {icon}
        </IconBadge>
      </div>
      <p className="absquare-kpi-value mt-4 text-[var(--text-primary)]">{value}</p>
      {hint && <p className="type-caption mt-2 text-[var(--text-muted)]">{hint}</p>}
      {sparkline && <div className="mt-4 h-10">{sparkline}</div>}
      {href && <p className="type-caption mt-4 text-[var(--accent-text)]">Open</p>}
    </>
  );

  const classes = cn("glass-1 rounded-2xl p-4 md:p-6", className);

  if (href) {
    return (
      <Link href={href} className={classes}>
        {body}
      </Link>
    );
  }
  return <section className={classes}>{body}</section>;
}
