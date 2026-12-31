"use client";

import { StatusBadge, type BadgeTone } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { formatLabel } from "@/lib/format-label";

export interface AttendanceLogRow {
  id: string;
  work_date: string;
  shift_name: string | null;
  is_night_shift: boolean;
  first_in_utc: string | null;
  last_out_utc: string | null;
  punch_source?: string | null;
  status: string;
}

const tone: Record<string, BadgeTone> = {
  present: "success",
  half_day: "warning",
  missing_punch: "warning",
  absent: "danger",
  holiday: "info",
  wo: "neutral",
};

function sourceLabel(source: string | null | undefined): string {
  if (!source) return "—";
  if (source === "pwa") return "Mobile";
  if (source === "web") return "Web";
  if (source === "biometric") return "Biometric";
  return formatLabel(source);
}

function formatPunch(value: string | null, workDate?: string): string {
  if (!value) return "N/A";
  const localDate = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date(value));
  const clock = new Intl.DateTimeFormat("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: "Asia/Kolkata",
  }).format(new Date(value));
  if (workDate && localDate !== workDate) return `${clock} next day`;
  return clock;
}

export function AttendanceLog({
  rows,
  year,
  month,
  onMonthChange,
}: {
  rows: AttendanceLogRow[];
  year: number;
  month: number;
  onMonthChange: (year: number, month: number) => void;
}) {
  const now = new Date();
  const years = [now.getFullYear(), now.getFullYear() - 1];

  return (
    <div className="space-y-4">
      <Card>
        <div className="grid gap-4 sm:grid-cols-3">
          <label className="type-body flex flex-col gap-2 font-medium text-[var(--text-primary)]">
            Period
            <select
              className="type-body h-12 rounded-lg border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] px-4 md:h-10"
              value="month"
              disabled
            >
              <option value="month">Month</option>
            </select>
          </label>
          <label className="type-body flex flex-col gap-2 font-medium text-[var(--text-primary)]">
            Year
            <select
              className="type-body h-12 rounded-lg border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] px-4 md:h-10"
              value={year}
              onChange={(event) => onMonthChange(Number(event.target.value), month)}
            >
              {years.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </label>
          <label className="type-body flex flex-col gap-2 font-medium text-[var(--text-primary)]">
            Month
            <select
              className="type-body h-12 rounded-lg border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] px-4 md:h-10"
              value={month}
              onChange={(event) => onMonthChange(year, Number(event.target.value))}
            >
              {Array.from({ length: 12 }, (_, index) => (
                <option key={index + 1} value={index + 1}>
                  {new Intl.DateTimeFormat("en-IN", { month: "long" }).format(new Date(2026, index, 1))}
                </option>
              ))}
            </select>
          </label>
        </div>
      </Card>

      {rows.length === 0 ? (
        <Card>
          <p className="type-body text-[var(--text-secondary)]">No attendance records for this month.</p>
        </Card>
      ) : (
        <ul className="space-y-4">
          {rows.map((row) => {
            const date = new Date(`${row.work_date}T12:00:00`);
            return (
              <li key={row.id}>
                <Card className="flex gap-4 p-0 md:p-0">
                  <div className="flex w-16 shrink-0 flex-col items-center justify-center rounded-l-2xl bg-[var(--accent)] px-2 py-4 text-[var(--on-accent)]">
                    <span className="type-heading tabular-nums">{date.getDate()}</span>
                    <span className="type-caption">
                      {new Intl.DateTimeFormat("en-IN", { weekday: "short" }).format(date)}
                    </span>
                    <span className="type-caption mt-1">
                      {new Intl.DateTimeFormat("en-IN", { month: "short", year: "numeric" }).format(date)}
                    </span>
                  </div>
                  <div className="min-w-0 flex-1 space-y-2 py-4 pr-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="type-body text-[var(--text-primary)]">
                        Time In: <span className="tabular-nums text-[var(--accent-text)]">{formatPunch(row.first_in_utc)}</span>
                      </p>
                      <p className="type-body text-[var(--text-primary)]">
                        Time Out: <span className="tabular-nums text-[var(--danger-fg)]">{formatPunch(row.last_out_utc, row.work_date)}</span>
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="type-body text-[var(--text-secondary)]">
                        Shift: {row.shift_name ?? (row.is_night_shift ? "Night" : "Day")}
                      </p>
                      <StatusBadge tone={tone[row.status] ?? "neutral"}>
                        {formatLabel(row.status)}
                      </StatusBadge>
                    </div>
                    <p className="type-caption text-[var(--text-muted)]">Source: {sourceLabel(row.punch_source)}</p>
                  </div>
                </Card>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
