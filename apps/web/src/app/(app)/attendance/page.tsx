"use client";

import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Clock, CloudSlash, MapPin, ArrowsClockwise } from "@phosphor-icons/react";
import { apiFetch, ApiError } from "@/lib/api-client";
import { generateId } from "@/lib/utils";
import { useAuth } from "@/lib/auth-context";
import {
  enqueueOfflinePunch,
  listQueuedPunches,
  removeQueuedPunch,
  type OfflineQueuedPunch,
} from "@/lib/offline-punch-queue";
import { AppShell } from "@/components/layout/app-shell";
import { StatusBadge, type BadgeTone } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { DataTable, type DataColumn } from "@/components/ui/data-table";
import { Tabs } from "@/components/ui/tabs";
import { Drawer } from "@/components/ui/drawer";
import { Input } from "@/components/ui/input";
import { useToast } from "@/components/ui/toast";
import { formatLabel } from "@/lib/format-label";
import { PageHeader } from "@/components/ui/page-header";

interface DailyItem {
  id: string;
  employee_id: string;
  employee_name: string;
  emp_code: string;
  work_date: string;
  shift_name: string | null;
  is_night_shift: boolean;
  first_in_utc: string | null;
  last_out_utc: string | null;
  status: string;
  worked_mins: number;
  late_mins: number;
  ot_mins: number;
  is_locked: boolean;
}

interface TeamMember {
  employee_id: string;
  employee_name: string;
  emp_code: string;
}

function localIsoDate(value = new Date()): string {
  const year = value.getFullYear();
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function formatPunch(value: string | null, workDate?: string): string {
  if (!value) return "--:--";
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

const attTone: Record<string, BadgeTone> = {
  present: "success",
  half_day: "warning",
  missing_punch: "warning",
  absent: "danger",
  holiday: "info",
  wo: "neutral",
};

export default function AttendancePage() {
  const { token, me } = useAuth();
  const queryClient = useQueryClient();
  const { pushToast } = useToast();

  const [isWfh, setIsWfh] = React.useState(false);
  const [queued, setQueued] = React.useState<OfflineQueuedPunch[]>([]);
  const [regOpen, setRegOpen] = React.useState(false);
  const [view, setView] = React.useState<"summary" | "history">("summary");
  const [scope, setScope] = React.useState<"self" | "team">("self");
  const teamRoles = new Set([
    "company_owner",
    "company_admin",
    "hr_head",
    "hr_executive",
    "dept_head",
    "reporting_manager",
    "team_leader",
  ]);
  const canViewTeam = (me?.role_codes ?? []).some((role) => teamRoles.has(role));

  React.useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("regularize") === "1") setRegOpen(true);
    if (params.get("view") === "history") setView("history");
    if (params.get("scope") === "team") setScope("team");
  }, []);
  const [regDate, setRegDate] = React.useState("");
  const [regIn, setRegIn] = React.useState("");
  const [regOut, setRegOut] = React.useState("");
  const [regReason, setRegReason] = React.useState("");

  const todayStr = localIsoDate();
  const monthStart = `${todayStr.slice(0, 8)}01`;
  const [startDate, setStartDate] = React.useState(monthStart);
  const [endDate, setEndDate] = React.useState(todayStr);
  const [employeeFilter, setEmployeeFilter] = React.useState("");
  const [shiftFilter, setShiftFilter] = React.useState("");
  const [exporting, setExporting] = React.useState(false);

  const teamMembersQ = useQuery({
    queryKey: ["attendance", "team-members", me?.tenant_id],
    enabled: Boolean(token && canViewTeam && scope === "team"),
    queryFn: () => apiFetch<TeamMember[]>("/attendance/team-members", { token }),
  });

  const dailyQ = useQuery({
    queryKey: ["attendance", "daily", me?.tenant_id, startDate, endDate, scope, employeeFilter, shiftFilter],
    enabled: Boolean(token && (scope === "self" || canViewTeam)),
    queryFn: () => {
      const params = new URLSearchParams({
        start_date: startDate,
        end_date: endDate,
        scope,
      });
      if (scope === "team" && employeeFilter) params.set("employee_id", employeeFilter);
      if (scope === "team" && shiftFilter) params.set("shift_kind", shiftFilter);
      return apiFetch<DailyItem[]>(`/attendance/daily?${params.toString()}`, { token });
    },
  });

  const downloadTeamReport = async () => {
    if (!token) return;
    setExporting(true);
    try {
      const params = new URLSearchParams({ start_date: startDate, end_date: endDate });
      if (employeeFilter) params.set("employee_id", employeeFilter);
      if (shiftFilter) params.set("shift_kind", shiftFilter);
      const base = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8001/api/v1";
      const res = await fetch(`${base}/attendance/daily/export?${params.toString()}`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) throw new Error("Export failed");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `team-attendance-${startDate}-to-${endDate}.xlsx`;
      link.click();
      URL.revokeObjectURL(url);
    } catch {
      pushToast({ tone: "error", title: "Could not download the attendance report" });
    } finally {
      setExporting(false);
    }
  };

  const syncOfflineQueue = React.useCallback(async () => {
    if (!token || !navigator.onLine) return;
    const pending = await listQueuedPunches();
    setQueued(pending);
    for (const item of pending) {
      try {
        await apiFetch("/attendance/punch", {
          method: "POST",
          token,
          body: JSON.stringify({
            punch_type: item.punch_type,
            source: "pwa",
            is_offline_synced: true,
            client_punch_utc: item.client_punch_utc,
            lat: item.lat,
            lng: item.lng,
            is_wfh: item.is_wfh,
          }),
        });
        await removeQueuedPunch(item.id);
      } catch {
        break;
      }
    }
    const remaining = await listQueuedPunches();
    setQueued(remaining);
    if (pending.length > remaining.length) {
      void queryClient.invalidateQueries({ queryKey: ["attendance"] });
      pushToast({ tone: "success", title: "Offline punches synced" });
    }
  }, [token, queryClient, pushToast]);

  React.useEffect(() => {
    void listQueuedPunches().then(setQueued);
    const onOnlineOrFocus = () => {
      if (document.visibilityState === "visible" || navigator.onLine) {
        void syncOfflineQueue();
      }
    };
    window.addEventListener("online", onOnlineOrFocus);
    document.addEventListener("visibilitychange", onOnlineOrFocus);
    return () => {
      window.removeEventListener("online", onOnlineOrFocus);
      document.removeEventListener("visibilitychange", onOnlineOrFocus);
    };
  }, [syncOfflineQueue]);

  const punchMutation = useMutation({
    mutationFn: async (punchType: "in" | "out") => {
      let lat: string | undefined;
      let lng: string | undefined;
      if ("geolocation" in navigator) {
        try {
          const pos = await new Promise<GeolocationPosition>((resolve, reject) =>
            navigator.geolocation.getCurrentPosition(resolve, reject, { timeout: 5000 })
          );
          lat = pos.coords.latitude.toFixed(6);
          lng = pos.coords.longitude.toFixed(6);
        } catch {
          // proceed for WFH or let backend enforce branch geofence policy
        }
      }

      if (!navigator.onLine) {
        await enqueueOfflinePunch({
          id: generateId(),
          punch_type: punchType,
          client_punch_utc: new Date().toISOString(),
          lat,
          lng,
          is_wfh: isWfh,
        });
        setQueued(await listQueuedPunches());
        return { offline: true };
      }

      return apiFetch<Record<string, unknown>>("/attendance/punch", {
        method: "POST",
        token,
        idempotencyKey: generateId(),
        body: JSON.stringify({
          punch_type: punchType,
          source: "pwa",
          lat,
          lng,
          is_wfh: isWfh,
        }),
      });
    },
    onSuccess: (res) => {
      if (
        typeof res === "object" &&
        res !== null &&
        "offline" in res &&
        Boolean((res as { offline?: boolean }).offline)
      ) {
        pushToast({ tone: "success", title: "Saved offline — will sync when online" });
      } else {
        void queryClient.invalidateQueries({ queryKey: ["attendance"] });
        pushToast({ tone: "success", title: "Attendance punch recorded" });
      }
    },
    onError: (err) => {
      pushToast({
        tone: "error",
        title: "Could not record punch",
        description: err instanceof ApiError ? err.message : undefined,
      });
    },
  });

  const regMutation = useMutation({
    mutationFn: () => {
      const outDate =
        regOut <= regIn
          ? localIsoDate(new Date(new Date(`${regDate}T12:00:00+05:30`).getTime() + 86_400_000))
          : regDate;
      return apiFetch("/attendance/regularizations", {
        method: "POST",
        token,
        idempotencyKey: generateId(),
        body: JSON.stringify({
          work_date: regDate,
          requested_in: new Date(`${regDate}T${regIn}:00+05:30`).toISOString(),
          requested_out: new Date(`${outDate}T${regOut}:00+05:30`).toISOString(),
          reason: regReason,
        }),
      });
    },
    onSuccess: () => {
      setRegOpen(false);
      pushToast({ tone: "success", title: "Regularization sent to manager" });
    },
    onError: (err) => {
      pushToast({
        tone: "error",
        title: "Regularization blocked",
        description: err instanceof ApiError ? err.message : undefined,
      });
    },
  });

  const columns: DataColumn<DailyItem>[] = [
    ...(scope === "team"
      ? [
          {
            key: "employee",
            header: "Employee",
            sortable: true,
            sortValue: (r: DailyItem) => r.employee_name,
            render: (r: DailyItem) => (
              <span>
                {r.employee_name}
                <span className="ml-2 whitespace-nowrap font-mono text-[12px] text-[var(--absquare-text-muted)]">{r.emp_code}</span>
              </span>
            ),
          } satisfies DataColumn<DailyItem>,
        ]
      : []),
    {
      key: "date",
      header: "Work Date",
      sortable: true,
      sortValue: (r) => r.work_date,
      render: (r) => <span className="whitespace-nowrap">{r.work_date}</span>,
    },
    {
      key: "shift",
      header: "Shift",
      render: (r) => r.shift_name ?? (r.is_night_shift ? "Night" : "Day"),
    },
    {
      key: "punch_in",
      header: "Punch In",
      render: (r) => formatPunch(r.first_in_utc),
    },
    {
      key: "punch_out",
      header: "Punch Out",
      render: (r) => formatPunch(r.last_out_utc, r.work_date),
    },
    {
      key: "status",
      header: "Status",
      render: (r) => <StatusBadge tone={attTone[r.status] ?? "neutral"}>{formatLabel(r.status)}</StatusBadge>,
    },
    {
      key: "worked",
      header: "Worked (hrs)",
      align: "right",
      render: (r) => `${(r.worked_mins / 60).toFixed(1)}h`,
    },
    {
      key: "late",
      header: "Late (mins)",
      align: "right",
      render: (r) => r.late_mins,
    },
    {
      key: "ot",
      header: "Overtime (mins)",
      align: "right",
      render: (r) => r.ot_mins,
    },
  ];

  return (
    <AppShell>
      <div className="space-y-5">
        {queued.length > 0 && (
          <div className="flex items-center justify-between rounded-[var(--absquare-radius-md)] border border-[var(--absquare-warning-border)] bg-[var(--absquare-warning-bg)] px-4 py-3 text-[13px] text-[var(--absquare-warning-fg)]">
            <span className="flex items-center gap-2 font-medium">
              <CloudSlash size={16} aria-hidden="true" />
              {queued.length} offline punch(es) pending sync
            </span>
            <Button size="sm" variant="outline" onClick={() => void syncOfflineQueue()}>
              <ArrowsClockwise size={14} aria-hidden="true" />
              Sync Now
            </Button>
          </div>
        )}

        <PageHeader
          title={
            scope === "team"
              ? "Team Attendance"
              : view === "history"
                ? "Attendance History"
                : "Attendance"
          }
          description={
            scope === "team"
              ? "Attendance for the employees you are allowed to view."
              : "Punch in and out, then review this month’s duty window."
          }
          actions={
            <Button variant="outline" onClick={() => setRegOpen(true)}>
              Request Regularization
            </Button>
          }
        />

        {canViewTeam && (
          <Tabs
            activeId={scope}
            onChange={(id) => setScope(id === "team" ? "team" : "self")}
            items={[
              { id: "self", label: "My Attendance" },
              { id: "team", label: "Team Attendance" },
            ]}
          />
        )}

        {scope === "team" && (
          <Card>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Input label="From date" type="date" value={startDate} onChange={(e) => setStartDate(e.target.value)} />
              <Input label="To date" type="date" value={endDate} onChange={(e) => setEndDate(e.target.value)} />
              <div className="flex flex-col gap-1.5">
                <label htmlFor="team-employee" className="text-[13px] font-medium">Employee</label>
                <select
                  id="team-employee"
                  value={employeeFilter}
                  onChange={(e) => setEmployeeFilter(e.target.value)}
                  className="h-10 rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] bg-[var(--absquare-bg-surface)] px-3 text-[14px]"
                >
                  <option value="">All employees</option>
                  {(teamMembersQ.data ?? []).map((member) => (
                    <option key={member.employee_id} value={member.employee_id}>
                      {member.employee_name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex flex-col gap-1.5">
                <label htmlFor="team-shift" className="text-[13px] font-medium">Shift</label>
                <select
                  id="team-shift"
                  value={shiftFilter}
                  onChange={(e) => setShiftFilter(e.target.value)}
                  className="h-10 rounded-[var(--absquare-radius-sm)] border border-[var(--absquare-border-default)] bg-[var(--absquare-bg-surface)] px-3 text-[14px]"
                >
                  <option value="">Day and night</option>
                  <option value="day">Day</option>
                  <option value="night">Night</option>
                </select>
              </div>
            </div>
            <div className="mt-3">
              <Button variant="outline" loading={exporting} onClick={() => void downloadTeamReport()}>
                Download Excel
              </Button>
            </div>
          </Card>
        )}

        {view === "summary" && scope === "self" && !me?.employee_id && (
          <Card>
            <p className="text-[14px] text-[var(--absquare-text-secondary)]">
              Punch In and Punch Out appear after this login is linked to an employee profile.
            </p>
          </Card>
        )}

        {view === "summary" && scope === "self" && me?.employee_id && (
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <h2 className="flex items-center gap-2 text-[16px] font-semibold">
                <Clock size={16} className="text-[var(--absquare-brand)]" aria-hidden="true" />
                Active duty window
              </h2>
              <label className="inline-flex items-center gap-2 text-[13px] text-[var(--absquare-text-secondary)]">
                <input
                  type="checkbox"
                  checked={isWfh}
                  onChange={(e) => setIsWfh(e.target.checked)}
                />
                <span>Tag as Work From Home (WFH) / Field</span>
              </label>
            </div>
            <div className="flex gap-2.5">
              <Button
                size="lg"
                loading={punchMutation.isPending}
                onClick={() => punchMutation.mutate("in")}
              >
                <MapPin size={16} aria-hidden="true" />
                Punch In
              </Button>
              <Button
                size="lg"
                variant="outline"
                loading={punchMutation.isPending}
                onClick={() => punchMutation.mutate("out")}
              >
                Punch Out
              </Button>
            </div>
          </div>
        </Card>
        )}

        <DataTable
          urlKey="q"
          exportName="attendance"
          columns={columns}
          rows={dailyQ.data ?? []}
          rowKey={(r) => r.id}
          isLoading={dailyQ.isLoading}
          emptyTitle={scope === "team" ? "No team attendance for these filters" : "No attendance records for this month"}
          emptyDescription={
            scope === "team"
              ? "Change the date, employee, or shift filter, or wait until those employees punch."
              : "Punch in above or import biometric punch logs to populate the daily register."
          }
        />
      </div>

      <Drawer open={regOpen} onClose={() => setRegOpen(false)} title="Attendance Regularization">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            regMutation.mutate();
          }}
          className="space-y-4"
        >
          <Input label="Work Date" type="date" required value={regDate} onChange={(e) => setRegDate(e.target.value)} />
          <div className="grid gap-3 sm:grid-cols-2">
            <Input label="Correct In Time" type="time" required value={regIn} onChange={(e) => setRegIn(e.target.value)} />
            <Input label="Correct Out Time" type="time" required value={regOut} onChange={(e) => setRegOut(e.target.value)} />
          </div>
          <p className="text-[12px] text-[var(--absquare-text-muted)]">
            If the out time is earlier than the in time, it is stored on the next calendar day for Evening and Night shifts.
          </p>
          <Input
            label="Reason"
            required
            placeholder="Missed biometric punch during client visit"
            value={regReason}
            onChange={(e) => setRegReason(e.target.value)}
          />
          <div className="flex justify-end gap-2 pt-3">
            <Button variant="outline" onClick={() => setRegOpen(false)}>Cancel</Button>
            <Button type="submit" loading={regMutation.isPending}>Submit Request</Button>
          </div>
        </form>
      </Drawer>
    </AppShell>
  );
}
