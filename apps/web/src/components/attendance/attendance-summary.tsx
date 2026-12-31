"use client";

import * as React from "react";
import {
  Bar,
  BarChart,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Card } from "@/components/ui/card";

export interface AttendanceDay {
  work_date: string;
  status: string;
}

const CHART_COLORS: Record<string, string> = {
  Absent: "#f3a8a8",
  "Day Offs": "#a5b0ff",
  Holidays: "#f5d08a",
  Leaves: "#f5d08a",
  "Missing punch": "#f5d08a",
  Presents: "#8ee0c0",
};

function monthLabel(year: number, month: number): string {
  return new Intl.DateTimeFormat("en-IN", { month: "long", year: "numeric" }).format(
    new Date(year, month - 1, 1)
  );
}

function daysInMonth(year: number, month: number): number {
  return new Date(year, month, 0).getDate();
}

export function AttendanceSummary({
  rows,
  year,
  month,
  leaveDays,
  onMonthChange,
}: {
  rows: AttendanceDay[];
  year: number;
  month: number;
  leaveDays: number;
  onMonthChange: (year: number, month: number) => void;
}) {
  const [chart, setChart] = React.useState<"bar" | "pie" | "donut">("bar");
  const now = new Date();
  const isCurrent = year === now.getFullYear() && month === now.getMonth() + 1;

  const counts = React.useMemo(() => {
    const tally = {
      present: 0,
      half_day: 0,
      absent: 0,
      missing_punch: 0,
      holiday: 0,
      wo: 0,
    };
    for (const row of rows) {
      if (row.status in tally) tally[row.status as keyof typeof tally] += 1;
    }
    const present = tally.present + tally.half_day * 0.5;
    const absent = tally.absent;
    const working = Math.max(rows.length - tally.holiday - tally.wo, 0);
    const paid = present + tally.holiday + tally.wo + leaveDays;
    const percent = working === 0 ? 0 : Math.round((present / working) * 100);
    return { ...tally, present, absent, working, paid, percent };
  }, [rows, leaveDays]);

  const chartData = [
    { name: "Absent", value: counts.absent },
    { name: "Day Offs", value: counts.wo },
    { name: "Holidays", value: counts.holiday },
    { name: "Leaves", value: leaveDays },
    { name: "Missing punch", value: counts.missing_punch },
    { name: "Presents", value: counts.present },
  ];

  const breakup = [
    ["Present", counts.present],
    ["Half day", counts.half_day],
    ["Absent", counts.absent],
    ["Missing punch", counts.missing_punch],
    ["Holiday", counts.holiday],
    ["Weekly off", counts.wo],
    ["Leave", leaveDays],
  ] as const;

  return (
    <div className="space-y-4">
      <Card>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="type-caption text-[var(--text-muted)]">Showing data for</p>
            <p className="type-heading mt-1 text-[var(--text-primary)]">{monthLabel(year, month)}</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {isCurrent && (
              <span className="type-caption rounded-full bg-[var(--accent-soft)] px-4 py-2 text-[var(--accent-text)]">
                Current
              </span>
            )}
            <label className="sr-only" htmlFor="attendance-month">
              Month
            </label>
            <select
              id="attendance-month"
              value={`${year}-${String(month).padStart(2, "0")}`}
              onChange={(event) => {
                const [nextYear, nextMonth] = event.target.value.split("-").map(Number);
                onMonthChange(nextYear, nextMonth);
              }}
              className="type-body h-12 rounded-lg border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] px-4 text-[var(--text-primary)] md:h-10"
            >
              {Array.from({ length: 12 }, (_, index) => {
                const date = new Date(now.getFullYear(), now.getMonth() - index, 1);
                const value = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
                return (
                  <option key={value} value={value}>
                    {monthLabel(date.getFullYear(), date.getMonth() + 1)}
                  </option>
                );
              })}
            </select>
          </div>
        </div>
      </Card>

      <Card>
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 className="type-heading text-[var(--text-primary)]">Attendance Overview</h2>
            <p className="type-body mt-1 text-[var(--text-secondary)]">Performance for the period</p>
          </div>
          <span className="type-caption rounded-full bg-[var(--accent-soft)] px-4 py-2 tabular-nums text-[var(--accent-text)]">
            {daysInMonth(year, month)} days in month
          </span>
        </div>
        <div className="mt-6 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="type-caption text-[var(--text-muted)]">Present</p>
            <p className="type-display mt-1 tabular-nums text-[var(--text-primary)]">
              {counts.present.toFixed(2)}
              <span className="type-body ml-2 text-[var(--text-secondary)]">days</span>
            </p>
            <p className="type-caption mt-1 text-[var(--text-muted)]">
              out of {counts.working.toFixed(2)} working
            </p>
          </div>
          <div
            className="flex h-24 w-24 items-center justify-center rounded-full border-4 border-[var(--accent)]"
            aria-label={`${counts.percent} percent present`}
          >
            <span className="type-heading tabular-nums text-[var(--text-primary)]">{counts.percent}%</span>
          </div>
        </div>
        <div className="mt-6 grid gap-4 sm:grid-cols-3">
          <div className="rounded-2xl border border-[var(--danger-border)] bg-[var(--danger-bg)] p-4">
            <p className="type-caption text-[var(--danger-fg)]">Absent</p>
            <p className="type-heading mt-2 tabular-nums text-[var(--danger-fg)]">{counts.absent.toFixed(2)}</p>
          </div>
          <div className="rounded-2xl border border-[var(--warning-border)] bg-[var(--warning-bg)] p-4">
            <p className="type-caption text-[var(--warning-fg)]">Leaves</p>
            <p className="type-heading mt-2 tabular-nums text-[var(--warning-fg)]">{leaveDays.toFixed(2)}</p>
          </div>
          <div className="rounded-2xl border border-[var(--success-border)] bg-[var(--success-bg)] p-4">
            <p className="type-caption text-[var(--success-fg)]">Paid</p>
            <p className="type-heading mt-2 tabular-nums text-[var(--success-fg)]">{counts.paid.toFixed(2)}</p>
          </div>
        </div>
      </Card>

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <h2 className="type-heading text-[var(--text-primary)]">Distribution</h2>
          <div className="flex gap-2" role="group" aria-label="Chart type">
            {(["bar", "pie", "donut"] as const).map((kind) => (
              <button
                key={kind}
                type="button"
                onClick={() => setChart(kind)}
                className={`type-body min-h-12 rounded-lg px-4 capitalize md:min-h-10 ${
                  chart === kind
                    ? "bg-[var(--accent)] text-[var(--on-accent)]"
                    : "bg-[var(--glass-1-fill)] text-[var(--text-secondary)]"
                }`}
              >
                {kind}
              </button>
            ))}
          </div>
        </div>
        <div className="mt-4 h-64">
          <ResponsiveContainer width="100%" height="100%">
            {chart === "bar" ? (
              <BarChart data={chartData}>
                <XAxis dataKey="name" tick={{ fill: "var(--text-secondary)", fontSize: 12 }} />
                <YAxis allowDecimals tick={{ fill: "var(--text-secondary)", fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="value" radius={[8, 8, 0, 0]}>
                  {chartData.map((item) => (
                    <Cell key={item.name} fill={CHART_COLORS[item.name]} />
                  ))}
                </Bar>
              </BarChart>
            ) : (
              <PieChart>
                <Pie
                  data={chartData}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={chart === "donut" ? 56 : 0}
                  outerRadius={88}
                >
                  {chartData.map((item) => (
                    <Cell key={item.name} fill={CHART_COLORS[item.name]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            )}
          </ResponsiveContainer>
        </div>
      </Card>

      <Card>
        <h2 className="type-heading text-[var(--text-primary)]">Attendance Breakup</h2>
        <ul className="mt-4 divide-y divide-[var(--glass-1-border)]">
          {breakup.map(([label, value]) => (
            <li key={label} className="flex items-center justify-between gap-4 py-4">
              <span className="type-body text-[var(--text-secondary)]">{label}</span>
              <span className="type-body tabular-nums text-[var(--text-primary)]">{Number(value).toFixed(2)}</span>
            </li>
          ))}
        </ul>
        <p className="type-caption mt-2 text-[var(--text-muted)]">
          {rows.length === 0
            ? "No attendance records for this month yet."
            : `${rows.length} recorded day${rows.length === 1 ? "" : "s"} in ${monthLabel(year, month)}`}
        </p>
      </Card>
    </div>
  );
}
