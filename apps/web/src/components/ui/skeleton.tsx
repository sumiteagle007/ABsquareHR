import { cn } from "@/lib/utils";

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={cn(
        "animate-pulse rounded-[var(--absquare-radius-sm)] bg-[var(--absquare-bg-subtle)]",
        className
      )}
    />
  );
}
