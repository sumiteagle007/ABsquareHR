import * as React from "react";
import { cn } from "@/lib/utils";

export type IconDomain = "core" | "talent" | "time" | "absence" | "ops";
export type IconBadgeSize = "nav" | "kpi";

const domainClass: Record<IconDomain, string> = {
  core: "bg-[var(--absquare-domain-core-bg)] text-[var(--absquare-domain-core-fg)]",
  talent: "bg-[var(--absquare-domain-talent-bg)] text-[var(--absquare-domain-talent-fg)]",
  time: "bg-[var(--absquare-domain-time-bg)] text-[var(--absquare-domain-time-fg)]",
  absence: "bg-[var(--absquare-domain-absence-bg)] text-[var(--absquare-domain-absence-fg)]",
  ops: "bg-[var(--absquare-domain-ops-bg)] text-[var(--absquare-domain-ops-fg)]",
};

export function IconBadge({
  domain = "core",
  size = "kpi",
  active = false,
  className,
  children,
}: {
  domain?: IconDomain;
  size?: IconBadgeSize;
  active?: boolean;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center justify-center rounded-lg",
        size === "nav" ? "h-8 w-8" : "h-10 w-10",
        active ? "bg-[var(--absquare-brand)] text-white" : domainClass[domain],
        className
      )}
    >
      {children}
    </span>
  );
}
