"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { apiFetch, ApiError } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { AppShell } from "@/components/layout/app-shell";
import { StatusBadge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";

interface HolidayItem {
  id: string;
  holiday_date: string;
  name: string;
  is_optional: boolean;
}

export default function HolidaysPage() {
  const { token, me } = useAuth();
  const year = new Date().getFullYear();
  const [optionalOnly, setOptionalOnly] = React.useState(false);

  React.useEffect(() => {
    setOptionalOnly(new URLSearchParams(window.location.search).get("optional") === "1");
  }, []);
  const holidaysQ = useQuery({
    queryKey: ["attendance", "holidays", me?.tenant_id, year],
    enabled: Boolean(token),
    queryFn: () => apiFetch<HolidayItem[]>(`/attendance/holidays?year=${year}`, { token }),
  });

  const holidays = [...(holidaysQ.data ?? [])]
    .filter((holiday) => !optionalOnly || holiday.is_optional)
    .sort((a, b) => a.holiday_date.localeCompare(b.holiday_date));

  return (
    <AppShell>
      <div className="space-y-4">
        <div>
          <h1 className="text-[24px] font-semibold tracking-tight">
            {optionalOnly ? "Optional Holiday" : "Holiday List"}
          </h1>
          <p className="text-[14px] text-[var(--karya-text-secondary)]">
            Company and branch holidays for {year}.
          </p>
        </div>
        <Card>
          {holidaysQ.isLoading ? (
            <p className="text-[13px] text-[var(--karya-text-muted)]">Loading holidays…</p>
          ) : holidaysQ.isError ? (
            <p className="text-[13px] text-[var(--karya-danger-fg)]">
              {holidaysQ.error instanceof ApiError ? holidaysQ.error.message : "Could not load holidays."}
            </p>
          ) : holidays.length === 0 ? (
            <p className="py-6 text-center text-[13px] text-[var(--karya-text-muted)]">
              No holidays have been added for {year} yet.
            </p>
          ) : (
            <ul className="divide-y divide-[var(--karya-border-default)]">
              {holidays.map((holiday) => (
                <li key={holiday.id} className="flex items-center justify-between gap-3 py-3">
                  <div>
                    <p className="text-[14px] font-medium">{holiday.name}</p>
                    <p className="text-[12px] text-[var(--karya-text-secondary)]">{holiday.holiday_date}</p>
                  </div>
                  {holiday.is_optional && <StatusBadge tone="info">Optional</StatusBadge>}
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </AppShell>
  );
}
