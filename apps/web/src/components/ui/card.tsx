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
        "rounded-xl border border-[var(--absquare-border-default)] bg-[var(--absquare-bg-surface)] p-4 shadow-xs md:p-5",
        className
      )}
    >
      {children}
    </section>
  );
}
