"use client";

import * as React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Clock, CloudOff, MapPin, RefreshCw } from "lucide-react";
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

interface DailyItem {
  id: string;
  employee_id: string;
  employee_name: string;
  emp_code: string;
  work_date: string;
  status: string;
  worked_mins: number;
  late_mins: number;
  ot_mins: number;
  is_locked: boolean;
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

  const todayStr = new Date().toISOString().slice(0, 10);
  const monthStart = `${todayStr.slice(0, 8)}01`;

  const dailyQ = useQuery({
    queryKey: ["attendance", "daily", me?.tenant_id, monthStart, todayStr, scope],
    enabled: Boolean(token && (scope === "self" || canViewTeam)),
    queryFn: () =>
      apiFetch<DailyItem[]>(
        `/attendance/daily?start_date=${monthStart}&end_date=${todayStr}&scope=${scope}`,
        { token }
      ),
  });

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
        title: "Punch failed",
        description: err instanceof ApiError ? err.message : undefined,
      });
    },
  });

  const regMutation = useMutation({
    mutationFn: () =>
      apiFetch("/attendance/regularizations", {
        method: "POST",
        token,
        idempotencyKey: generateId(),
        body: JSON.stringify({
          work_date: regDate,
          requested_in: new Date(`${regDate}T${regIn}:00`).toISOString(),
          requested_out: new Date(`${regDate}T${regOut}:00`).toISOString(),
          reason: regReason,
        }),
      }),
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
                <span className="ml-2 font-mono text-[12px] text-[var(--karya-text-muted)]">{r.emp_code}</span>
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
      key: "status",
      header: "Status",
      render: (r) => <StatusBadge tone={attTone[r.status] ?? "neutral"}>{r.status}</StatusBadge>,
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
          <div className="flex items-center justify-between rounded-[var(--karya-radius-md)] border border-[var(--karya-warning-border)] bg-[var(--karya-warning-bg)] px-4 py-3 text-[13px] text-[var(--karya-warning-fg)]">
            <span className="flex items-center gap-2 font-medium">
              <CloudOff className="h-4 w-4" aria-hidden="true" />
              {queued.length} offline punch(es) pending sync
            </span>
            <Button size="sm" variant="outline" onClick={() => void syncOfflineQueue()}>
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
              Sync Now
            </Button>
          </div>
        )}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-[24px] font-semibold tracking-tight">
              {scope === "team"
                ? "Team Attendance"
                : view === "history"
                  ? "Attendance History"
                  : "Attendance Summary"}
            </h1>
            <p className="text-[14px] text-[var(--karya-text-secondary)]">
              {scope === "team"
                ? "Attendance for the employees you are allowed to view."
                : "Your own attendance for this month."}
            </p>
          </div>
          <Button variant="outline" onClick={() => setRegOpen(true)}>
            Request Regularization
          </Button>
        </div>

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

        {view === "summary" && scope === "self" && (
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <h2 className="flex items-center gap-2 text-[16px] font-semibold">
                <Clock className="h-4 w-4 text-[var(--karya-brand)]" aria-hidden="true" />
                Quick Punch (Web / Mobile PWA)
              </h2>
              <label className="inline-flex items-center gap-2 text-[13px] text-[var(--karya-text-secondary)]">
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
                <MapPin className="h-4 w-4" aria-hidden="true" />
                Clock In
              </Button>
              <Button
                size="lg"
                variant="outline"
                loading={punchMutation.isPending}
                onClick={() => punchMutation.mutate("out")}
              >
                Clock Out
              </Button>
            </div>
          </div>
        </Card>
        )}

        <DataTable
          columns={columns}
          rows={dailyQ.data ?? []}
          rowKey={(r) => r.id}
          isLoading={dailyQ.isLoading}
          emptyTitle={scope === "team" ? "No team attendance for this month" : "No attendance records for this month"}
          emptyDescription={
            scope === "team"
              ? "Team records appear here after those employees punch or a daily record is created."
              : "Clock in above or import biometric punch logs to populate the daily register."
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
