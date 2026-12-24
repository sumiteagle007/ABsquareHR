import * as React from "react";
import { cn } from "@/lib/utils";

export function Card({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <section
      className={cn(
        "rounded-xl border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] p-4 shadow-xs md:p-5",
        className
      )}
    >
      {children}
    </section>
  );
}
