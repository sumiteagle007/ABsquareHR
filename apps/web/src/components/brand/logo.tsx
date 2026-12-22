import Image from "next/image";
import Link from "next/link";
import { cn } from "@/lib/utils";

export function KaryaLogo({
  href = "/",
  className,
  priority = false,
}: {
  href?: string | null;
  className?: string;
  priority?: boolean;
}) {
  const image = (
    <Image
      src="/brand/karyahr-logo.png"
      alt="KaryaHR — Complete HRMS Solutions"
      width={220}
      height={56}
      priority={priority}
      className={cn("h-10 w-auto object-contain", className)}
    />
  );

  if (!href) {
    return image;
  }

  return (
    <Link href={href} className="inline-flex items-center" aria-label="KaryaHR home">
      {image}
    </Link>
  );
}
