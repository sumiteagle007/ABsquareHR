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
    <section className={cn("glass-1 rounded-2xl p-4 md:p-6", className)}>
      {children}
    </section>
  );
}
