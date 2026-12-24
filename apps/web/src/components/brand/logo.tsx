import Image from "next/image";
import Link from "next/link";
import { cn } from "@/lib/utils";

export function BrandLogo({
  href = "/",
  className,
  priority = false,
  compact = false,
}: {
  href?: string | null;
  className?: string;
  priority?: boolean;
  compact?: boolean;
}) {
  const mark = (
    <span className={cn("inline-flex items-center gap-2", className)}>
      <Image
        src="/brand/absquare-mark.png"
        alt="ABsquareHR"
        width={180}
        height={180}
        priority={priority}
        className={cn("object-contain", compact ? "h-8 w-8" : "h-9 w-9")}
      />
      {compact ? null : (
        <span className="text-base font-semibold tracking-tight text-[var(--absquare-text-primary)]" aria-hidden="true">
          ABsquareHR
        </span>
      )}
    </span>
  );

  if (!href) {
    return mark;
  }

  return (
    <Link href={href} className="inline-flex items-center" aria-label="ABsquareHR home">
      {mark}
    </Link>
  );
}
