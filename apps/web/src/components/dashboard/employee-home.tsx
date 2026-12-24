"use client";

import * as React from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDown,
  ArrowUp,
  Briefcase,
  CalendarDays,
  CheckCircle2,
  ClipboardList,
  Clock,
  FileText,
  Coffee,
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

interface BreakSession {
  id: string;
  started_at: string;
  ended_at: string | null;
  duration_seconds: number;
  is_active: boolean;
}

interface BreakToday {
  work_date: string;
  break_count: number;
  total_seconds: number;
  active_break: BreakSession | null;
  sessions: BreakSession[];
}

interface InboxItem {
  entity_type: string;
}

interface TeamToday {
  present_count: number;
  total_direct_reports: number;
  members: Array<{ employee_id: string; employee_name: string; emp_code: string; status: string }>;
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

function formatPunchTime(value: string | null, workDate?: string): string {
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

function formatDuration(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins}m ${secs.toString().padStart(2, "0")}s`;
}

function formatDay(value: string): string {
  const date = new Date(`${value}T00:00:00+05:30`);
  const day = new Intl.DateTimeFormat("en-GB", { day: "2-digit", timeZone: "Asia/Kolkata" }).format(date);
  const month = new Intl.DateTimeFormat("en-GB", { month: "long", timeZone: "Asia/Kolkata" }).format(date);
  return `${day}-${month}`;
}

export function EmployeeHome() {
  const { token, me } = useAuth();
  const queryClient = useQueryClient();
  const { pushToast } = useToast();
  const scrollerRef = React.useRef<HTMLDivElement>(null);
  const settleTimer = React.useRef<number | null>(null);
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

  const breaksQ = useQuery({
    queryKey: ["breaks", "today", me?.tenant_id],
    enabled: Boolean(token && me?.employee_id && permSet.has("attendance.view")),
    queryFn: () => apiFetch<BreakToday>("/attendance/breaks/today", { token }),
    refetchInterval: 15000,
  });

  const teamTodayQ = useQuery({
    queryKey: ["attendance", "team-today", me?.tenant_id],
    enabled: Boolean(token && me?.employee_id && permSet.has("attendance.view")),
    queryFn: () => apiFetch<TeamToday>("/attendance/team-today", { token }),
  });

  const inboxQ = useQuery({
    queryKey: ["dashboard", "inbox-items", me?.tenant_id],
    enabled: Boolean(token && (canApproveLeave || canApproveAttendance)),
    queryFn: () => apiFetch<{ items: InboxItem[] }>("/inbox", { token }),
  });

  const breakMut = useMutation({
    mutationFn: () =>
      apiFetch(breaksQ.data?.active_break ? "/attendance/breaks/end" : "/attendance/breaks/start", {
        method: "POST",
        token,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["breaks"] });
      pushToast({
        tone: "success",
        title: breaksQ.data?.active_break ? "Break ended" : "Break started",
      });
    },
    onError: (err: unknown) => {
      pushToast({
        tone: "error",
        title: "Could not update break",
        description: err instanceof ApiError ? err.message : undefined,
      });
    },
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
        { href: "/leave?apply=1", label: "Apply Leave", icon: FileText, tone: "bg-emerald-50 text-emerald-700" },
        { href: "/leave?view=summary", label: "Leave Summary", icon: ClipboardList, tone: "bg-sky-50 text-sky-700" },
        { href: "/leave?view=history", label: "Leave History", icon: History, tone: "bg-rose-50 text-rose-700" },
      ],
    });
  }
  if (permSet.has("attendance.view")) {
    groups.push({
      id: "od",
      title: "OD",
      icon: Briefcase,
      links: [
        { href: "/od", label: "OD", icon: Briefcase, tone: "bg-orange-50 text-orange-700" },
        { href: "/od?view=history", label: "OD Log History", icon: History, tone: "bg-sky-50 text-sky-700" },
      ],
    });
    groups.push({
      id: "breaks",
      title: "Breaks",
      icon: Coffee,
      links: [
        { href: "/breaks", label: "Start / End Break", icon: Coffee, tone: "bg-amber-50 text-amber-700" },
        { href: "/breaks?tab=history", label: "View Break Details", icon: History, tone: "bg-sky-50 text-sky-700" },
      ],
    });
  }
  if (permSet.has("attendance.create")) {
    groups.push({
      id: "regularization",
      title: "Regularization",
      icon: UserRound,
      links: [{ href: "/attendance?regularize=1", label: "Regularization", icon: Clock, tone: "bg-amber-50 text-amber-700" }],
    });
  }
  groups.push({
    id: "employee",
    title: "Employee",
    icon: UserRound,
    links: [
      { href: "/holidays", label: "Holiday List", icon: Palmtree, tone: "bg-teal-50 text-teal-700" },
      { href: "/ess", label: "ESS & Policies", icon: UserRound, tone: "bg-indigo-50 text-indigo-700" },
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
      links.push({
        href: "/inbox?type=od_request",
        label: "OD Days Approval",
        icon: Briefcase,
        tone: "bg-sky-50 text-sky-700",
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
  if (permSet.has("attendance.view")) {
    groups.push({
      id: "attendance",
      title: "Attendance",
      icon: CalendarDays,
      links: [
        { href: "/attendance", label: "Attendance Summary", icon: ClipboardList, tone: "bg-violet-50 text-violet-700" },
        { href: "/attendance?view=history", label: "Attendance History", icon: History, tone: "bg-amber-50 text-amber-700" },
      ],
    });
  }

  const loopSlides = groups.length > 1 ? [groups[groups.length - 1], ...groups, groups[0]] : groups;

  const slideStep = (node: HTMLDivElement): number => {
    const slide = node.firstElementChild as HTMLElement | null;
    return slide ? slide.offsetWidth + 12 : node.clientWidth;
  };

  const settleCarousel = () => {
    const node = scrollerRef.current;
    if (!node || groups.length < 2) return;
    const step = slideStep(node);
    const index = Math.round(node.scrollLeft / Math.max(step, 1));
    if (index <= 0) {
      node.scrollTo({ left: step * groups.length, behavior: "auto" });
      setActiveGroup(groups.length - 1);
      return;
    }
    if (index >= groups.length + 1) {
      node.scrollTo({ left: step, behavior: "auto" });
      setActiveGroup(0);
      return;
    }
    setActiveGroup(index - 1);
  };

  const onScroll = () => {
    if (settleTimer.current !== null) window.clearTimeout(settleTimer.current);
    settleTimer.current = window.setTimeout(settleCarousel, 80);
  };

  React.useEffect(() => {
    const node = scrollerRef.current;
    if (!node || groups.length < 2) return;
    node.scrollTo({ left: slideStep(node), behavior: "auto" });
    setActiveGroup(0);
  }, [groups.length]);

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
              {working ? "Working" : today?.last_punch_type === "out" ? "Punched Out" : "Not Punched"}
            </span>
          </div>

          <section className="rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] p-4">
            <h2 className="text-[15px] font-semibold text-[var(--karya-brand)]">Today&apos;s Attendance</h2>
            <div className="mt-3 flex items-center gap-3">
              <div className="min-w-0 flex-1 space-y-2 text-[14px]">
                <p className="flex items-center gap-1.5">
                  <ArrowDown className="h-3.5 w-3.5 text-[var(--karya-success-fg)]" aria-hidden="true" />
                  <span className="text-[var(--karya-success-fg)]">Punch In</span>
                  <span className="text-[var(--karya-text-secondary)]"> : </span>
                  <span className="font-semibold tabular-nums">{formatPunchTime(today?.first_in_utc ?? null, today?.work_date)}</span>
                </p>
                <p className="flex items-center gap-1.5">
                  <ArrowUp className="h-3.5 w-3.5 text-[var(--karya-warning-fg)]" aria-hidden="true" />
                  <span className="text-[var(--karya-warning-fg)]">Punch Out</span>
                  <span className="text-[var(--karya-text-secondary)]"> : </span>
                  <span className="font-semibold tabular-nums">
                    {formatPunchTime(today?.last_punch_type === "out" ? today.last_out_utc : null, today?.work_date)}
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

          <section className="rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] p-4">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-[15px] font-semibold text-[var(--karya-brand)]">Today&apos;s Break Summary</h2>
              <Button
                variant={breaksQ.data?.active_break ? "destructive" : "outline"}
                size="sm"
                loading={breakMut.isPending}
                onClick={() => breakMut.mutate()}
              >
                <span className="inline-flex items-center gap-1.5">
                  <Coffee className="h-4 w-4" aria-hidden="true" />
                  {breaksQ.data?.active_break ? "End Break" : "Start Break"}
                </span>
              </Button>
            </div>
            <p className="mt-2 text-[13px] text-[var(--karya-text-secondary)]">
              {breaksQ.data
                ? `${breaksQ.data.break_count} break${breaksQ.data.break_count === 1 ? "" : "s"} • ${formatDuration(breaksQ.data.total_seconds)} total`
                : "No breaks recorded today"}
            </p>
            <ul className="mt-2 space-y-1 text-[13px]">
              {(breaksQ.data?.sessions ?? []).slice(-5).map((session, index) => (
                <li key={session.id} className="flex justify-between gap-3">
                  <span>Break {index + 1}</span>
                  <span className="tabular-nums">
                    {session.is_active ? `Active • ${formatDuration(session.duration_seconds)}` : formatDuration(session.duration_seconds)}
                  </span>
                </li>
              ))}
            </ul>
            <Link href="/breaks" className="mt-2 inline-block text-[12px] text-[var(--karya-brand)]">
              View break details →
            </Link>
          </section>

          {teamTodayQ.data && teamTodayQ.data.total_direct_reports > 0 && (
            <section
              id="team-attendance-today"
              className="rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] p-4"
            >
              <h2 className="text-[15px] font-semibold text-[var(--karya-brand)]">Team Attendance (Today)</h2>
              <p className="mt-2 text-[22px] font-semibold tabular-nums">
                Present Today: {teamTodayQ.data.present_count} / {teamTodayQ.data.total_direct_reports}
              </p>
              <ul className="mt-2 space-y-1 text-[13px]">
                {teamTodayQ.data.members.map((member) => (
                  <li key={member.employee_id} className="flex justify-between gap-3">
                    <span>
                      {member.employee_name}{" "}
                      <span className="font-mono text-[12px] text-[var(--karya-text-muted)]">{member.emp_code}</span>
                    </span>
                    <span className="capitalize">{member.status.replace("_", " ")}</span>
                  </li>
                ))}
              </ul>
            </section>
          )}
        </>
      )}

      <section>
        <h2 className="text-center text-[15px] font-semibold text-[var(--karya-brand)]">Quick Links</h2>
        <div
          ref={scrollerRef}
          onScroll={onScroll}
          className="mt-3 flex snap-x snap-mandatory gap-3 overflow-x-auto pb-2 [-ms-overflow-style:none] [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
        >
          {loopSlides.map((group, slideIndex) => {
            const GroupIcon = group.icon;
            return (
              <article
                key={`${group.id}-${slideIndex}`}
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
                      <Link key={`${link.href}-${link.label}`} href={link.href} className="flex flex-col items-center gap-2 text-center">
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
          <div className="mt-1 flex justify-center gap-1.5">
            {groups.map((group, index) => (
              <button
                key={group.id}
                type="button"
                aria-label={`Show ${group.title}`}
                aria-current={index === activeGroup ? "true" : undefined}
                className={`h-1.5 rounded-full ${index === activeGroup ? "w-4 bg-[var(--karya-brand)]" : "w-1.5 bg-[var(--karya-border-strong)]"}`}
                onClick={() => {
                  const node = scrollerRef.current;
                  if (!node) return;
                  const step = slideStep(node);
                  node.scrollTo({ left: step * (groups.length > 1 ? index + 1 : index), behavior: "smooth" });
                  setActiveGroup(index);
                }}
              />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
