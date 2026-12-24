"use client";

import * as React from "react";
import Link from "next/link";
import {
  Briefcase,
  CalendarCheck,
  CalendarDays,
  CheckCircle2,
  ClipboardList,
  Clock,
  FileText,
  History,
  Home,
  LogOut,
  Palmtree,
  UserRound,
} from "lucide-react";
import type { AuthMe } from "@/lib/auth-context";
import { KaryaLogo } from "@/components/brand/logo";
import { filterNavForUser } from "@/components/layout/sidebar";

interface MenuLink {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  show: boolean;
}

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return parts.slice(0, 2).map((part) => part[0]?.toUpperCase() ?? "").join("") || "KH";
}

function roleLabel(role: string): string {
  return role
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

export function MobileMenu({
  me,
  open,
  onClose,
  onLogout,
}: {
  me: AuthMe | null;
  open: boolean;
  onClose: () => void;
  onLogout: () => void;
}) {
  const permSet = React.useMemo(() => new Set(me?.permissions ?? []), [me]);

  React.useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const links: MenuLink[] = [
    { href: "/dashboard", label: "Dashboard", icon: Home, show: true },
    { href: "/leave", label: "Leave", icon: CalendarDays, show: permSet.has("leave.view") },
    { href: "/production", label: "Production", icon: ClipboardList, show: permSet.has("production.view") },
    { href: "/od", label: "OD", icon: Briefcase, show: permSet.has("attendance.view") },
    {
      href: "/od?view=history",
      label: "OD Log History",
      icon: History,
      show: permSet.has("attendance.view"),
    },
    {
      href: "/attendance?regularize=1",
      label: "Regularization",
      icon: Clock,
      show: permSet.has("attendance.create"),
    },
    {
      href: "/inbox?type=attendance_regularization",
      label: "Regularization Approval",
      icon: CheckCircle2,
      show: permSet.has("attendance.approve"),
    },
    {
      href: "/inbox?type=od_request",
      label: "OD Days Approval",
      icon: CheckCircle2,
      show: permSet.has("attendance.approve"),
    },
    {
      href: "/inbox?type=leave_request",
      label: "Leave Approval",
      icon: CalendarCheck,
      show: permSet.has("leave.approve"),
    },
    { href: "/holidays", label: "Holiday List", icon: Palmtree, show: permSet.has("attendance.view") },
    { href: "/shifts", label: "Shifts & Rosters", icon: Clock, show: permSet.has("attendance.edit") },
    {
      href: "/attendance",
      label: "Attendance Summary",
      icon: ClipboardList,
      show: permSet.has("attendance.view"),
    },
    {
      href: "/attendance?view=history",
      label: "Attendance History",
      icon: History,
      show: permSet.has("attendance.view"),
    },
    {
      href: "/attendance?scope=team",
      label: "Team Attendance",
      icon: ClipboardList,
      show: (me?.role_codes ?? []).some((role) =>
        [
          "company_owner",
          "company_admin",
          "hr_head",
          "hr_executive",
          "dept_head",
          "reporting_manager",
          "team_leader",
        ].includes(role)
      ),
    },
    { href: "/ess", label: "ESS & Policies", icon: UserRound, show: true },
    {
      href: "/holidays?optional=1",
      label: "Optional Holiday",
      icon: FileText,
      show: permSet.has("attendance.view"),
    },
  ];

  const shown = new Set(links.filter((link) => link.show).map((link) => link.href.split("?")[0]));
  const extra = filterNavForUser(me).filter((item) => !shown.has(item.href.split("?")[0]) && item.href !== "/ess");
  const role = me?.role_codes.find((code) => code !== "employee") ?? me?.role_codes[0];

  return (
    <div className="fixed inset-0 z-50 md:hidden">
      <button type="button" aria-label="Close menu" className="absolute inset-0 bg-black/40" onClick={onClose} />
      <aside className="absolute inset-y-0 left-0 flex w-[min(86vw,320px)] flex-col bg-[var(--karya-bg-surface)] shadow-xl">
        <div className="bg-[var(--karya-brand)] px-4 pb-4 pt-5 text-white">
          <span className="inline-flex rounded-md bg-white px-2 py-1">
            <KaryaLogo href="/dashboard" className="h-8" />
          </span>
          <div className="mt-4 flex items-center gap-3">
            <span className="flex h-11 w-11 items-center justify-center rounded-full bg-white/20 text-[14px] font-semibold">
              {initials(me?.full_name ?? "")}
            </span>
            <div className="min-w-0">
              <p className="truncate text-[15px] font-semibold">{me?.full_name}</p>
              {role && (
                <span className="mt-1 inline-flex rounded-full bg-white/15 px-2 py-0.5 text-[11px] font-medium">
                  {roleLabel(role)}
                </span>
              )}
            </div>
          </div>
        </div>
        <nav aria-label="Menu" className="flex-1 overflow-y-auto py-2">
          {links
            .filter((link) => link.show)
            .map((link) => {
              const Icon = link.icon;
              return (
                <Link
                  key={link.href}
                  href={link.href}
                  onClick={onClose}
                  className="flex min-h-[46px] items-center gap-3 border-b border-[var(--karya-border-default)] px-4 text-[15px] text-[var(--karya-text-primary)]"
                >
                  <Icon className="h-4 w-4 text-[var(--karya-text-secondary)]" aria-hidden="true" />
                  {link.label}
                </Link>
              );
            })}
          {extra.map((item) => {
            const Icon = item.icon;
            return (
              <Link
                key={item.id}
                href={item.href}
                onClick={onClose}
                className="flex min-h-[46px] items-center gap-3 border-b border-[var(--karya-border-default)] px-4 text-[15px] text-[var(--karya-text-primary)]"
              >
                <Icon className="h-4 w-4 text-[var(--karya-text-secondary)]" aria-hidden="true" />
                {item.label}
              </Link>
            );
          })}
        </nav>
        <button
          type="button"
          onClick={onLogout}
          className="flex min-h-[52px] items-center gap-3 border-t border-[var(--karya-border-default)] px-4 text-[15px] font-medium text-[var(--karya-danger-fg)]"
        >
          <LogOut className="h-4 w-4" aria-hidden="true" />
          Sign out
        </button>
      </aside>
    </div>
  );
}
