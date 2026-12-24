"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  BookOpen,
  Briefcase,
  CalendarDays,
  CheckCircle2,
  Circle,
  Clock,
  Inbox,
  IndianRupee,
  Megaphone,
  ShieldCheck,
  Sparkles,
  Trash2,
  Users,
} from "lucide-react";
import { apiFetch, ApiError } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { generateId } from "@/lib/utils";
import { AppShell } from "@/components/layout/app-shell";
import { EmployeeHome } from "@/components/dashboard/employee-home";
import { StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";

interface SupportGrant {
  id: string;
  tenant_id: string;
  access_level: "read_only" | "edit";
  reason: string;
  expires_at: string;
  revoked_at: string | null;
  created_at: string;
}

interface LeaveBalanceSummary {
  leave_type_id: string;
  leave_code: string;
  leave_name: string;
  available: string;
}

interface TodayAttItem {
  status: string;
  worked_mins: number;
}

interface AnnouncementItem {
  id: string;
  title: string;
  content: string;
  is_pinned: boolean;
  published_at: string;
}

interface EmployeePageSummary {
  total: number;
}

interface InboxSummary {
  items: Array<{ id: string }>;
}

interface TeamToday {
  present_count: number;
  total_direct_reports: number;
}

const CHECKLIST_LINKS: Record<string, string> = {
  legal_entity: "/org",
  org_policies: "/org",
  employee_import: "/employees",
  dry_run_payroll: "/payroll",
};

export default function DashboardPage() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { token, me, isLoading } = useAuth();
  const { pushToast } = useToast();

  const [reason, setReason] = React.useState("");
  const [accessLevel, setAccessLevel] = React.useState<"read_only" | "edit">("read_only");
  const [durationHours, setDurationHours] = React.useState<4 | 24>(4);

  React.useEffect(() => {
    if (!isLoading && !token) {
      router.replace("/login");
    }
  }, [isLoading, token, router]);

  const permSet = React.useMemo(() => new Set(me?.permissions ?? []), [me]);
  const hasNonSelfRole = Boolean(me?.role_codes.some((r) => r !== "employee"));
  const canManageSupport = permSet.has("support_access.view");
  const canViewDirectory = hasNonSelfRole && permSet.has("emp.view");
  const canViewInbox = [
    "leave.approve",
    "attendance.approve",
    "payroll.run.approve",
    "expense.approve",
    "emp.approve",
    "exit.approve",
    "recruitment.approve",
    "performance.approve",
  ].some((p) => permSet.has(p));

  const empSummaryQ = useQuery({
    queryKey: ["dashboard", "employees-count", me?.tenant_id],
    enabled: Boolean(token && canViewDirectory),
    queryFn: () => apiFetch<EmployeePageSummary>("/employees?page=1&page_size=1", { token }),
  });

  const leaveBalancesQ = useQuery({
    queryKey: ["dashboard", "leave-balances", me?.tenant_id],
    enabled: Boolean(token && permSet.has("leave.view")),
    queryFn: () => apiFetch<LeaveBalanceSummary[]>("/leave/balances", { token }),
  });

  const teamTodayQ = useQuery({
    queryKey: ["attendance", "team-today", me?.tenant_id],
    enabled: Boolean(token && me?.employee_id && permSet.has("attendance.view")),
    queryFn: () => apiFetch<TeamToday>("/attendance/team-today", { token }),
  });

  const todayAttQ = useQuery({
    queryKey: ["attendance", "today", me?.tenant_id],
    enabled: Boolean(token && me?.employee_id && permSet.has("attendance.view")),
    queryFn: () => apiFetch<TodayAttItem>("/attendance/today", { token }),
  });

  const inboxQ = useQuery({
    queryKey: ["dashboard", "inbox", me?.tenant_id],
    enabled: Boolean(token && canViewInbox),
    queryFn: () => apiFetch<InboxSummary>("/inbox", { token }),
  });

  const announcementsQ = useQuery({
    queryKey: ["dashboard", "announcements", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<AnnouncementItem[]>("/ess/announcements", { token }),
  });

  const grantsQuery = useQuery({
    queryKey: ["support-access", me?.tenant_id],
    enabled: Boolean(token && canManageSupport),
    queryFn: () => apiFetch<SupportGrant[]>("/support-access", { token }),
  });

  const createGrant = useMutation({
    mutationFn: () =>
      apiFetch<SupportGrant>("/support-access", {
        method: "POST",
        token,
        idempotencyKey: generateId(),
        body: JSON.stringify({
          access_level: accessLevel,
          duration_hours: durationHours,
          reason,
        }),
      }),
    onSuccess: () => {
      setReason("");
      void queryClient.invalidateQueries({ queryKey: ["support-access", me?.tenant_id] });
      pushToast({ tone: "success", title: "Temporary Support Access granted" });
    },
    onError: (err) => {
      pushToast({
        tone: "error",
        title: "Could not grant support access",
        description: err instanceof ApiError ? err.message : undefined,
      });
    },
  });

  const revokeGrant = useMutation({
    mutationFn: (grantId: string) =>
      apiFetch<SupportGrant>(`/support-access/${grantId}`, {
        method: "DELETE",
        token,
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["support-access", me?.tenant_id] });
      pushToast({ tone: "success", title: "Support access revoked immediately" });
    },
  });

  if (isLoading || !me) {
    return (
      <AppShell>
        <div className="space-y-4">
          <Skeleton className="h-8 w-64" />
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <Skeleton className="h-28 w-full" />
            <Skeleton className="h-28 w-full" />
            <Skeleton className="h-28 w-full" />
            <Skeleton className="h-28 w-full" />
          </div>
          <Skeleton className="h-56 w-full" />
        </div>
      </AppShell>
    );
  }

  const totalLeaveAvailable = (leaveBalancesQ.data ?? []).reduce(
    (sum, b) => sum + (Number(b.available) || 0),
    0
  );
  const todayPunch = todayAttQ.data;
  const pendingInboxCount = inboxQ.data?.items.length ?? 0;

  const quickActions: Array<{
    label: string;
    href: string;
    icon: React.ComponentType<{ className?: string }>;
    show: boolean;
  }> = [
    { label: "Attendance", href: "/attendance", icon: Clock, show: permSet.has("attendance.view") },
    { label: "Apply Leave", href: "/leave", icon: CalendarDays, show: permSet.has("leave.view") },
    { label: "Task Inbox", href: "/inbox", icon: Inbox, show: canViewInbox },
    { label: "Employees", href: "/employees", icon: Users, show: canViewDirectory },
    {
      label: permSet.has("payroll.run.view") ? "Payroll" : "My Payslips & Tax",
      href: "/payroll",
      icon: IndianRupee,
      show: permSet.has("payroll.run.view") || permSet.has("payroll.payslip.self"),
    },
    {
      label: "Recruitment & ATS",
      href: "/recruitment",
      icon: Briefcase,
      show: permSet.has("recruitment.view"),
    },
    {
      label: "AI Co-Pilot & Analytics",
      href: "/ai",
      icon: Sparkles,
      show: permSet.has("ai.copilot.use"),
    },
    { label: "ESS & Policies", href: "/ess", icon: BookOpen, show: true },
  ].filter((a) => a.show);

  return (
    <AppShell>
      <div className="space-y-6">
        <EmployeeHome />

        <div className="hidden flex-wrap items-center justify-between gap-3 md:flex">
          <div>
            <h1 className="text-[24px] font-semibold tracking-tight text-[var(--karya-text-primary)]">
              Welcome, {me.full_name}
            </h1>
            <p className="mt-0.5 text-[14px] text-[var(--karya-text-secondary)]">
              Workspace: <span className="font-medium">{me.tenant_name}</span> (
              <span className="font-mono text-[12px]">{me.tenant_slug}</span>)
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {me.role_codes.map((role) => (
              <StatusBadge key={role} tone="info">
                {role}
              </StatusBadge>
            ))}
          </div>
        </div>

        {/* Live Role-Aware KPI Cards */}
        <div className="hidden gap-4 sm:grid-cols-2 md:grid lg:grid-cols-4">
          <Link
            href="/attendance"
            className="rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] p-4 transition-colors hover:border-[var(--karya-brand)]"
          >
            <div className="flex items-center justify-between text-[12px] font-medium text-[var(--karya-text-secondary)]">
              <span>Today&apos;s Attendance</span>
              <Clock className="h-4 w-4 text-[var(--karya-brand)]" aria-hidden="true" />
            </div>
            <p className="mt-2 text-[22px] font-semibold capitalize">
              {todayPunch ? todayPunch.status.replace(/_/g, " ") : "Not Punched"}
            </p>
            <p className="mt-0.5 text-[12px] text-[var(--karya-text-muted)]">
              {todayPunch
                ? `${(todayPunch.worked_mins / 60).toFixed(1)} hrs logged today`
                : "Click to record web/WFH punch →"}
            </p>
          </Link>

          {teamTodayQ.data && teamTodayQ.data.total_direct_reports > 0 && (
            <a
              href="#team-attendance-today"
              className="rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] p-4 transition-colors hover:border-[var(--karya-brand)]"
            >
              <div className="flex items-center justify-between text-[12px] font-medium text-[var(--karya-text-secondary)]">
                <span>Team Attendance (Today)</span>
                <Users className="h-4 w-4 text-[var(--karya-brand)]" aria-hidden="true" />
              </div>
              <p className="mt-2 tabular-nums text-[22px] font-semibold">
                Present Today: {teamTodayQ.data.present_count} / {teamTodayQ.data.total_direct_reports}
              </p>
              <p className="mt-0.5 text-[12px] text-[var(--karya-text-muted)]">
                Direct reports present vs total
              </p>
            </a>
          )}

          <Link
            href="/leave"
            className="rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] p-4 transition-colors hover:border-[var(--karya-brand)]"
          >
            <div className="flex items-center justify-between text-[12px] font-medium text-[var(--karya-text-secondary)]">
              <span>Available Paid Leave</span>
              <CalendarDays className="h-4 w-4 text-[var(--karya-brand)]" aria-hidden="true" />
            </div>
            <p className="mt-2 tabular-nums text-[22px] font-semibold">
              {totalLeaveAvailable.toFixed(1)} days
            </p>
            <p className="mt-0.5 text-[12px] text-[var(--karya-text-muted)]">
              {(leaveBalancesQ.data ?? []).map((b) => `${b.leave_code}: ${b.available}`).join(" • ") ||
                "View leave ledger →"}
            </p>
          </Link>

          {canViewDirectory ? (
            <Link
              href="/employees"
              className="rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] p-4 transition-colors hover:border-[var(--karya-brand)]"
            >
              <div className="flex items-center justify-between text-[12px] font-medium text-[var(--karya-text-secondary)]">
                <span>Employees</span>
                <Users className="h-4 w-4 text-[var(--karya-brand)]" aria-hidden="true" />
              </div>
              <p className="mt-2 tabular-nums text-[22px] font-semibold">
                {empSummaryQ.data?.total ?? "—"}
              </p>
              <p className="mt-0.5 text-[12px] text-[var(--karya-text-muted)]">
                Open Employees →
              </p>
            </Link>
          ) : (
            <Link
              href="/payroll"
              className="rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] p-4 transition-colors hover:border-[var(--karya-brand)]"
            >
              <div className="flex items-center justify-between text-[12px] font-medium text-[var(--karya-text-secondary)]">
                <span>My Payslips &amp; Tax</span>
                <IndianRupee className="h-4 w-4 text-[var(--karya-brand)]" aria-hidden="true" />
              </div>
              <p className="mt-2 text-[22px] font-semibold">FY 2026-27</p>
              <p className="mt-0.5 text-[12px] text-[var(--karya-text-muted)]">
                Compare New vs Old regime &amp; payslips →
              </p>
            </Link>
          )}

          {canViewInbox ? (
            <Link
              href="/inbox"
              className="rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] p-4 transition-colors hover:border-[var(--karya-brand)]"
            >
              <div className="flex items-center justify-between text-[12px] font-medium text-[var(--karya-text-secondary)]">
                <span>Pending Action Items</span>
                <Inbox className="h-4 w-4 text-[var(--karya-brand)]" aria-hidden="true" />
              </div>
              <p className="mt-2 tabular-nums text-[22px] font-semibold">{pendingInboxCount}</p>
              <p className="mt-0.5 text-[12px] text-[var(--karya-text-muted)]">
                Open Task Inbox →
              </p>
            </Link>
          ) : (
            <Link
              href="/ess"
              className="rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] p-4 transition-colors hover:border-[var(--karya-brand)]"
            >
              <div className="flex items-center justify-between text-[12px] font-medium text-[var(--karya-text-secondary)]">
                <span>ESS &amp; Policies</span>
                <BookOpen className="h-4 w-4 text-[var(--karya-brand)]" aria-hidden="true" />
              </div>
              <p className="mt-2 text-[22px] font-semibold">ESS</p>
              <p className="mt-0.5 text-[12px] text-[var(--karya-text-muted)]">
                SOPs, profile changes &amp; HR queries →
              </p>
            </Link>
          )}
        </div>

        {/* Quick Actions Bar */}
        <Card className="hidden md:block">
          <h2 className="text-[15px] font-semibold">Quick Actions</h2>
          <div className="mt-3 flex flex-wrap gap-2.5">
            {quickActions.map((act) => {
              const Icon = act.icon;
              return (
                <Link
                  key={act.href + act.label}
                  href={act.href}
                  className="inline-flex items-center gap-2 rounded-[var(--karya-radius-sm)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-subtle)] px-3.5 py-2 text-[13px] font-medium text-[var(--karya-text-primary)] transition-colors hover:border-[var(--karya-brand)] hover:text-[var(--karya-brand)]"
                >
                  <Icon className="h-3.5 w-3.5 text-[var(--karya-brand)]" aria-hidden="true" />
                  <span>{act.label}</span>
                </Link>
              );
            })}
          </div>
        </Card>

        {/* Announcements + Interactive Workspace Setup Checklist */}
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <div className="flex items-center justify-between">
              <h2 className="flex items-center gap-2 text-[16px] font-semibold">
                <Megaphone className="h-4 w-4 text-[var(--karya-brand)]" aria-hidden="true" />
                <span>Company Announcements</span>
              </h2>
              <Link href="/ess" className="text-[12px] font-medium text-[var(--karya-brand)] hover:underline">
                View all
              </Link>
            </div>
            <div className="mt-3 divide-y divide-[var(--karya-border-default)]">
              {(announcementsQ.data ?? []).length === 0 ? (
                <p className="py-6 text-center text-[13px] text-[var(--karya-text-muted)]">
                  NA
                </p>
              ) : (
                (announcementsQ.data ?? []).slice(0, 3).map((a) => (
                  <div key={a.id} className="py-3">
                    <div className="flex items-center gap-2">
                      <span className="text-[14px] font-medium">{a.title}</span>
                      {a.is_pinned && <StatusBadge tone="info">Pinned</StatusBadge>}
                    </div>
                    <p className="mt-1 text-[13px] text-[var(--karya-text-secondary)]">
                      {a.content}
                    </p>
                  </div>
                ))
              )}
            </div>
          </Card>

          {hasNonSelfRole && (
            <Card>
              <div id="checklist" className="flex items-center justify-between">
                <div>
                  <h2 className="text-[16px] font-semibold">Workspace Readiness Checklist</h2>
                  <p className="mt-0.5 text-[12.5px] text-[var(--karya-text-secondary)]">
                    Live database configuration status — click any step to open its module.
                  </p>
                </div>
                <span className="tabular-nums text-[13px] font-semibold text-[var(--karya-brand)]">
                  {me.setup_checklist.filter((c) => c.completed).length} /{" "}
                  {me.setup_checklist.length}
                </span>
              </div>

              <ul className="mt-3 divide-y divide-[var(--karya-border-default)]">
                {me.setup_checklist.map((item) => {
                  const targetHref = CHECKLIST_LINKS[item.id] ?? "/org";
                  return (
                    <li key={item.id}>
                      <Link
                        href={targetHref}
                        className="flex items-center justify-between gap-3 py-3 transition-colors hover:text-[var(--karya-brand)]"
                      >
                        <div className="flex items-center gap-3">
                          {item.completed ? (
                            <CheckCircle2
                              className="h-5 w-5 shrink-0 text-[var(--karya-success-fg)]"
                              aria-hidden="true"
                            />
                          ) : (
                            <Circle
                              className="h-5 w-5 shrink-0 text-[var(--karya-text-muted)]"
                              aria-hidden="true"
                            />
                          )}
                          <span className="text-[13.5px] font-medium">{item.title}</span>
                        </div>
                        <span className="flex items-center gap-1.5">
                          <StatusBadge tone={item.completed ? "success" : "warning"}>
                            {item.completed ? "Ready" : item.phase}
                          </StatusBadge>
                          <ArrowRight className="h-3.5 w-3.5 text-[var(--karya-text-muted)]" />
                        </span>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </Card>
          )}
        </div>

        {/* Consent-Based Support Access Governance (D-007 / BUG-002) */}
        {canManageSupport && (
          <Card>
            <div id="support-access" className="flex items-start justify-between gap-4">
              <div>
                <h2 className="flex items-center gap-2 text-[18px] font-semibold">
                  <ShieldCheck className="h-5 w-5 text-[var(--karya-brand)]" aria-hidden="true" />
                  <span>Zero-Trust Support Access Grants</span>
                </h2>
                <p className="mt-0.5 text-[13px] text-[var(--karya-text-secondary)]">
                  Platform Super Admins have zero default access. Read-only grants enforce{" "}
                  <code className="font-mono text-[12px]">SET TRANSACTION READ ONLY</code> in PostgreSQL.
                </p>
              </div>
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                if (reason.trim().length >= 5) createGrant.mutate();
              }}
              className="mt-4 grid gap-3 sm:grid-cols-4"
            >
              <div className="sm:col-span-2">
                <Input
                  label="Support Ticket / Reason"
                  required
                  minLength={5}
                  placeholder="Verify Maharashtra PT rule mapping"
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                />
              </div>
              <div className="flex flex-col gap-1.5">
                <label htmlFor="access_level" className="text-[13px] font-medium">
                  Access Level
                </label>
                <select
                  id="access_level"
                  value={accessLevel}
                  onChange={(e) => setAccessLevel(e.target.value as "read_only" | "edit")}
                  className="h-10 rounded-[var(--karya-radius-sm)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] px-3 text-[14px]"
                >
                  <option value="read_only">Read-Only (DB Enforced)</option>
                  <option value="edit">Edit (Audited)</option>
                </select>
              </div>
              <div className="flex items-end gap-2">
                <select
                  aria-label="Duration"
                  value={durationHours}
                  onChange={(e) => setDurationHours(Number(e.target.value) as 4 | 24)}
                  className="h-10 rounded-[var(--karya-radius-sm)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] px-2 text-[14px]"
                >
                  <option value={4}>4h</option>
                  <option value={24}>24h</option>
                </select>
                <Button
                  type="submit"
                  size="lg"
                  loading={createGrant.isPending}
                  disabled={reason.trim().length < 5}
                >
                  Grant
                </Button>
              </div>
            </form>

            <div className="mt-5">
              {grantsQuery.isLoading ? (
                <Skeleton className="h-20 w-full" />
              ) : (grantsQuery.data ?? []).length === 0 ? (
                <p className="rounded-[var(--karya-radius-sm)] border border-dashed border-[var(--karya-border-default)] p-4 text-center text-[13px] text-[var(--karya-text-muted)]">
                  No support access grants issued. Platform administrators cannot view your tenant data.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-[13px]">
                    <thead className="border-b border-[var(--karya-border-default)] bg-[var(--karya-bg-subtle)] text-[11px] uppercase tracking-wider text-[var(--karya-text-secondary)]">
                      <tr>
                        <th className="px-3 py-2.5">Level</th>
                        <th className="px-3 py-2.5">Reason</th>
                        <th className="px-3 py-2.5">Expires</th>
                        <th className="px-3 py-2.5">Status</th>
                        <th className="px-3 py-2.5 text-right">Action</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[var(--karya-border-default)]">
                      {(grantsQuery.data ?? []).map((g) => {
                        const active = !g.revoked_at && new Date(g.expires_at) > new Date();
                        return (
                          <tr key={g.id}>
                            <td className="px-3 py-2.5 font-mono text-[12px]">{g.access_level}</td>
                            <td className="px-3 py-2.5">{g.reason}</td>
                            <td className="px-3 py-2.5 tabular-nums">
                              {new Date(g.expires_at).toLocaleString()}
                            </td>
                            <td className="px-3 py-2.5">
                              <StatusBadge tone={active ? "success" : "neutral"}>
                                {g.revoked_at ? "Revoked" : active ? "Active" : "Expired"}
                              </StatusBadge>
                            </td>
                            <td className="px-3 py-2.5 text-right">
                              {active && (
                                <Button
                                  variant="destructive"
                                  size="sm"
                                  loading={revokeGrant.isPending}
                                  onClick={() => revokeGrant.mutate(g.id)}
                                >
                                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                                  Revoke
                                </Button>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </Card>
        )}
      </div>
    </AppShell>
  );
}
