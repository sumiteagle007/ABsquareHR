"use client";

import * as React from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CalendarDays,
  CheckCircle2,
  ClipboardList,
  Clock,
  FileText,
  History,
  Palmtree,
  UserRound,
} from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api-client";
import { generateId } from "@/lib/utils";
import { useAuth } from "@/lib/auth-context";
import { Button } from "@/components/ui/button";
import { useToast } from "@/components/ui/toast";

interface TodayAttendance {
  work_date: string;
  status: string;
  shift_name: string | null;
  first_in_utc: string | null;
  last_out_utc: string | null;
  last_punch_type: "in" | "out" | null;
  next_punch_type: "in" | "out";
  worked_mins: number;
}

interface InboxItem {
  entity_type: string;
}

interface QuickLink {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  tone: string;
}

interface QuickGroup {
  id: string;
  title: string;
  icon: React.ComponentType<{ className?: string }>;
  links: QuickLink[];
}

function greetingForHour(hour: number): string {
  if (hour < 12) return "Good Morning";
  if (hour < 17) return "Good Afternoon";
  return "Good Evening";
}

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  const letters = parts.slice(0, 2).map((part) => part[0]?.toUpperCase() ?? "");
  return letters.join("") || "KH";
}

function formatPunchTime(value: string | null): string {
  if (!value) return "--:--";
  return new Intl.DateTimeFormat("en-IN", {
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
    timeZone: "Asia/Kolkata",
  }).format(new Date(value));
}

function formatDay(value: string): string {
  return new Intl.DateTimeFormat("en-IN", {
    day: "2-digit",
    month: "short",
    timeZone: "Asia/Kolkata",
  }).format(new Date(`${value}T00:00:00+05:30`));
}

export function EmployeeHome() {
  const { token, me } = useAuth();
  const queryClient = useQueryClient();
  const { pushToast } = useToast();
  const scrollerRef = React.useRef<HTMLDivElement>(null);
  const [activeGroup, setActiveGroup] = React.useState(0);

  const permSet = React.useMemo(() => new Set(me?.permissions ?? []), [me]);
  const canPunch = Boolean(me?.employee_id) && permSet.has("attendance.create");
  const canApproveLeave = permSet.has("leave.approve");
  const canApproveAttendance = permSet.has("attendance.approve");

  const todayQ = useQuery({
    queryKey: ["attendance", "today", me?.tenant_id],
    enabled: Boolean(token && me?.employee_id && permSet.has("attendance.view")),
    queryFn: () => apiFetch<TodayAttendance>("/attendance/today", { token }),
  });

  const inboxQ = useQuery({
    queryKey: ["dashboard", "inbox-items", me?.tenant_id],
    enabled: Boolean(token && (canApproveLeave || canApproveAttendance)),
    queryFn: () => apiFetch<{ items: InboxItem[] }>("/inbox", { token }),
  });

  const punchMut = useMutation({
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
          // The API decides whether a missing location is allowed.
        }
      }
      return apiFetch("/attendance/punch", {
        method: "POST",
        token,
        idempotencyKey: generateId(),
        body: JSON.stringify({
          punch_type: punchType,
          source: "pwa",
          lat,
          lng,
          is_wfh: false,
        }),
      });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["attendance"] });
      void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      pushToast({ tone: "success", title: "Attendance punch recorded" });
    },
    onError: (err: unknown) => {
      pushToast({
        tone: "error",
        title: "Could not record punch",
        description: err instanceof ApiError ? err.message : undefined,
      });
    },
  });

  const leavePending = (inboxQ.data?.items ?? []).filter((item) => item.entity_type === "leave_request").length;
  const regularizationPending = (inboxQ.data?.items ?? []).filter(
    (item) => item.entity_type === "attendance_regularization"
  ).length;

  const groups: QuickGroup[] = [];
  if (permSet.has("leave.view")) {
    groups.push({
      id: "leave",
      title: "Leave",
      icon: CalendarDays,
      links: [
        { href: "/leave?apply=1", label: "Leave Request", icon: FileText, tone: "bg-emerald-50 text-emerald-700" },
        { href: "/leave?view=summary", label: "Leave Summary", icon: ClipboardList, tone: "bg-sky-50 text-sky-700" },
        { href: "/leave?view=history", label: "Leave History", icon: History, tone: "bg-rose-50 text-rose-700" },
      ],
    });
  }
  groups.push({
    id: "employee",
    title: "Employee",
    icon: UserRound,
    links: [
      { href: "/attendance?regularize=1", label: "Regularization", icon: Clock, tone: "bg-amber-50 text-amber-700" },
      { href: "/holidays", label: "Holiday List", icon: Palmtree, tone: "bg-teal-50 text-teal-700" },
      { href: "/ess", label: "Profile", icon: UserRound, tone: "bg-indigo-50 text-indigo-700" },
    ],
  });
  if (canApproveAttendance || canApproveLeave) {
    const links: QuickLink[] = [];
    if (canApproveAttendance) {
      links.push({
        href: "/inbox?type=attendance_regularization",
        label: regularizationPending > 0 ? `Regularization (${regularizationPending})` : "Regularization Approval",
        icon: CheckCircle2,
        tone: "bg-emerald-50 text-emerald-700",
      });
    }
    if (canApproveLeave) {
      links.push({
        href: "/inbox?type=leave_request",
        label: leavePending > 0 ? `Leave Approval (${leavePending})` : "Leave Approval",
        icon: CalendarDays,
        tone: "bg-rose-50 text-rose-700",
      });
    }
    groups.push({
      id: "supervisor",
      title: "Supervisor Actions",
      icon: CheckCircle2,
      links,
    });
  }

  const onScroll = () => {
    const node = scrollerRef.current;
    if (!node) return;
    const index = Math.round(node.scrollLeft / Math.max(node.clientWidth * 0.86, 1));
    setActiveGroup(Math.min(Math.max(index, 0), groups.length - 1));
  };

  const hour = Number(
    new Intl.DateTimeFormat("en-GB", { hour: "numeric", hourCycle: "h23", timeZone: "Asia/Kolkata" }).format(new Date())
  );
  const today = todayQ.data;
  const working = today?.last_punch_type === "in";
  const nextPunch = today?.next_punch_type ?? "in";

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-3">
        <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-[var(--karya-brand)] text-[15px] font-semibold text-white">
          {initials(me?.full_name ?? "")}
        </div>
        <div className="min-w-0">
          <p className="text-[13px] text-[var(--karya-text-secondary)]">{greetingForHour(hour)}</p>
          <p className="truncate text-[20px] font-semibold tracking-tight">{me?.full_name}</p>
        </div>
      </div>

      {me?.employee_id && permSet.has("attendance.view") && (
        <>
          <div className="flex items-center gap-3 rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] px-3 py-2.5 text-[13px]">
            <CalendarDays className="h-4 w-4 text-[var(--karya-brand)]" aria-hidden="true" />
            <span className="shrink-0 whitespace-nowrap font-medium">{today ? formatDay(today.work_date) : "Today"}</span>
            <span className="text-[var(--karya-text-muted)]">·</span>
            <span className="min-w-0 truncate text-[var(--karya-brand)]">{today?.shift_name ?? "No shift assigned"}</span>
            <span
              className={`ml-auto shrink-0 font-medium ${working ? "text-[var(--karya-success-fg)]" : "text-[var(--karya-text-secondary)]"}`}
            >
              {working ? "Working" : today?.last_punch_type === "out" ? "Punched out" : "Not punched"}
            </span>
          </div>

          <section className="rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] p-4">
            <h2 className="text-[15px] font-semibold text-[var(--karya-brand)]">Today&apos;s Attendance</h2>
            <div className="mt-3 flex items-center gap-3">
              <div className="min-w-0 flex-1 space-y-2 text-[14px]">
                <p>
                  <span className="text-[var(--karya-success-fg)]">Punch In</span>
                  <span className="text-[var(--karya-text-secondary)]"> : </span>
                  <span className="font-semibold tabular-nums">{formatPunchTime(today?.first_in_utc ?? null)}</span>
                </p>
                <p>
                  <span className="text-[var(--karya-warning-fg)]">Punch Out</span>
                  <span className="text-[var(--karya-text-secondary)]"> : </span>
                  <span className="font-semibold tabular-nums">
                    {formatPunchTime(today?.last_punch_type === "out" ? today.last_out_utc : null)}
                  </span>
                </p>
              </div>
              {canPunch && (
                <Button
                  className={`shrink-0 whitespace-nowrap ${nextPunch === "out" ? "bg-[#DC2626] hover:bg-[#B91C1C]" : ""}`}
                  loading={punchMut.isPending}
                  onClick={() => punchMut.mutate(nextPunch)}
                >
                  <span className="inline-flex items-center gap-1.5 whitespace-nowrap">
                    <Clock className="h-4 w-4" aria-hidden="true" />
                    {nextPunch === "out" ? "Punch Out" : "Punch In"}
                  </span>
                </Button>
              )}
            </div>
            {todayQ.isError && (
              <p className="mt-2 text-[12px] text-[var(--karya-danger-fg)]">
                {todayQ.error instanceof ApiError ? todayQ.error.message : "Could not load today's attendance."}
              </p>
            )}
          </section>
        </>
      )}

      <section>
        <h2 className="text-center text-[15px] font-semibold text-[var(--karya-brand)]">Quick Links</h2>
        <div
          ref={scrollerRef}
          onScroll={onScroll}
          className="mt-3 flex snap-x snap-mandatory gap-3 overflow-x-auto pb-2 [-ms-overflow-style:none] [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
        >
          {groups.map((group) => {
            const GroupIcon = group.icon;
            return (
              <article
                key={group.id}
                className="w-[86%] shrink-0 snap-start rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] p-4 sm:w-[320px]"
              >
                <div className="flex items-center gap-2 border-b border-[var(--karya-border-default)] pb-3">
                  <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[var(--karya-bg-subtle)] text-[var(--karya-brand)]">
                    <GroupIcon className="h-4 w-4" aria-hidden="true" />
                  </span>
                  <h3 className="text-[16px] font-semibold">{group.title}</h3>
                </div>
                <div className="mt-4 grid grid-cols-3 gap-2">
                  {group.links.map((link) => {
                    const Icon = link.icon;
                    return (
                      <Link key={link.href} href={link.href} className="flex flex-col items-center gap-2 text-center">
                        <span className={`flex h-12 w-12 items-center justify-center rounded-2xl ${link.tone}`}>
                          <Icon className="h-5 w-5" aria-hidden="true" />
                        </span>
                        <span className="text-[12px] font-medium leading-4 text-[var(--karya-text-primary)]">
                          {link.label}
                        </span>
                      </Link>
                    );
                  })}
                </div>
              </article>
            );
          })}
        </div>
        {groups.length > 1 && (
          <div className="mt-1 flex justify-center gap-1.5" aria-hidden="true">
            {groups.map((group, index) => (
              <span
                key={group.id}
                className={`h-1.5 rounded-full ${index === activeGroup ? "w-4 bg-[var(--karya-brand)]" : "w-1.5 bg-[var(--karya-border-strong)]"}`}
              />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
