import * as React from "react";
import { cn } from "@/lib/utils";

export function PageHeader({
  title,
  description,
  breadcrumb,
  status,
  actions,
  className,
}: {
  title: string;
  description?: string;
  breadcrumb?: string;
  status?: React.ReactNode;
  actions?: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between", className)}>
      <div className="min-w-0">
        {breadcrumb && <p className="type-caption mb-2 text-[var(--text-muted)]">{breadcrumb}</p>}
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="type-display text-[var(--text-primary)]">{title}</h1>
          {status}
        </div>
        {description && (
          <p className="type-body mt-2 max-w-3xl text-[var(--text-secondary)]">{description}</p>
        )}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function PageShell({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return <div className={cn("space-y-6 md:space-y-8", className)}>{children}</div>;
}
