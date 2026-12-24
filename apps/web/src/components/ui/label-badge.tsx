import { StatusBadge } from "@/components/ui/badge";
import { formatLabel, labelTone } from "@/lib/format-label";

export function LabelBadge({
  value,
  className,
}: {
  value: string | null | undefined;
  className?: string;
}) {
  return (
    <StatusBadge tone={labelTone(value)} className={className}>
      {formatLabel(value)}
    </StatusBadge>
  );
}
