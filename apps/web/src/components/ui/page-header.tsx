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
    <div className={cn("flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between", className)}>
      <div className="min-w-0">
        {breadcrumb && (
          <p className="mb-1 text-[12px] font-medium text-[var(--text-muted)]">{breadcrumb}</p>
        )}
        <div className="flex flex-wrap items-center gap-2">
          <h1 className="absquare-page-title text-[var(--text-primary)]">{title}</h1>
          {status}
        </div>
        {description && (
          <p className="mt-1 max-w-3xl text-[14px] text-[var(--text-secondary)]">{description}</p>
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
  return <div className={cn("space-y-4 md:space-y-6", className)}>{children}</div>;
}
