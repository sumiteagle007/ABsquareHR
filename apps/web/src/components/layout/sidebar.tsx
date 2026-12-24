"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BookOpen,
  Briefcase,
  Building2,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Clock,
  Coffee,
  FileBarChart2,
  GitFork,
  Home,
  Inbox,
  IndianRupee,
  Palmtree,
  Plug,
  Receipt,
  Settings,
  ShieldCheck,
  Sparkles,
  Target,
  ClipboardList,
  UserCheck,
  UserMinus,
  Users,
} from "lucide-react";
import { cn } from "@/lib/utils";
import type { AuthMe } from "@/lib/auth-context";
import { KaryaLogo } from "@/components/brand/logo";

export interface NavItem {
  id: string;
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  requiredPermissions?: string[];
  requireNonSelfRoleForView?: boolean;
  ownerOrAdminOnly?: boolean;
  availableInSprint1?: boolean;
}

export const NAV_ITEMS: NavItem[] = [
  { id: "dashboard", label: "Dashboard", href: "/dashboard", icon: Home, availableInSprint1: true },
  {
    id: "inbox",
    label: "Task Inbox",
    href: "/inbox",
    icon: Inbox,
    requiredPermissions: [
      "leave.approve",
      "attendance.approve",
      "payroll.run.approve",
      "expense.approve",
      "emp.approve",
      "exit.approve",
      "recruitment.approve",
      "performance.approve",
    ],
    availableInSprint1: true,
  },
  {
    id: "org",
    label: "Organization",
    href: "/org",
    icon: Building2,
    requiredPermissions: ["org.create", "org.edit"],
    availableInSprint1: true,
  },
  {
    id: "employees",
    label: "Employees",
    href: "/employees",
    icon: Users,
    requiredPermissions: ["emp.view", "emp.create", "emp.edit"],
    requireNonSelfRoleForView: true,
    availableInSprint1: true,
  },
  {
    id: "org-chart",
    label: "Org Chart",
    href: "/org-chart",
    icon: GitFork,
    requiredPermissions: ["org.view"],
    availableInSprint1: true,
  },
  {
    id: "recruitment",
    label: "Recruitment & ATS",
    href: "/recruitment",
    icon: Briefcase,
    requiredPermissions: [
      "recruitment.view",
      "recruitment.create",
      "recruitment.feedback",
      "recruitment.referral",
    ],
    availableInSprint1: true,
  },
  {
    id: "onboarding",
    label: "Onboarding & Assets",
    href: "/onboarding",
    icon: UserCheck,
    requiredPermissions: ["emp.create", "emp.edit"],
    requireNonSelfRoleForView: true,
    availableInSprint1: true,
  },
  {
    id: "attendance",
    label: "Attendance",
    href: "/attendance",
    icon: Clock,
    requiredPermissions: ["attendance.view"],
    availableInSprint1: true,
  },
  {
    id: "shifts",
    label: "Shifts & Rosters",
    href: "/shifts",
    icon: Clock,
    requiredPermissions: ["attendance.edit"],
    availableInSprint1: true,
  },
  {
    id: "od",
    label: "OD",
    href: "/od",
    icon: Briefcase,
    requiredPermissions: ["attendance.view"],
    availableInSprint1: true,
  },
  {
    id: "breaks",
    label: "Breaks",
    href: "/breaks",
    icon: Coffee,
    requiredPermissions: ["attendance.view"],
    availableInSprint1: true,
  },
  {
    id: "holidays",
    label: "Holiday List",
    href: "/holidays",
    icon: Palmtree,
    requiredPermissions: ["attendance.view"],
    availableInSprint1: true,
  },
  {
    id: "leave",
    label: "Leave",
    href: "/leave",
    icon: CalendarDays,
    requiredPermissions: ["leave.view"],
    availableInSprint1: true,
  },
  {
    id: "production",
    label: "Production",
    href: "/production",
    icon: ClipboardList,
    requiredPermissions: ["production.view"],
    availableInSprint1: true,
  },
  {
    id: "payroll",
    label: "Payroll",
    href: "/payroll",
    icon: IndianRupee,
    // Strictly hidden from Company Admin unless explicitly granted by Owner (BUG-008)
    requiredPermissions: ["payroll.run.view", "payroll.payslip.self"],
    availableInSprint1: true,
  },
  {
    id: "performance",
    label: "Performance & OKRs",
    href: "/performance",
    icon: Target,
    requiredPermissions: ["performance.view", "performance.cycle.manage"],
    availableInSprint1: true,
  },
  {
    id: "expenses",
    label: "Expenses",
    href: "/expenses",
    icon: Receipt,
    requiredPermissions: ["expense.view", "expense.create"],
    availableInSprint1: true,
  },
  {
    id: "ess",
    label: "ESS & Policies",
    href: "/ess",
    icon: BookOpen,
    availableInSprint1: true,
  },
  {
    id: "exits",
    label: "Exits & F&F",
    href: "/exits",
    icon: UserMinus,
    requiredPermissions: ["exit.view", "exit.self.resign", "exit.create"],
    availableInSprint1: true,
  },
  {
    id: "reports",
    label: "Reports",
    href: "/reports",
    icon: FileBarChart2,
    requiredPermissions: ["reports.view"],
    availableInSprint1: true,
  },
  {
    id: "ai",
    label: "AI Co-Pilot & Analytics",
    href: "/ai",
    icon: Sparkles,
    requiredPermissions: ["ai.copilot.use"],
    availableInSprint1: true,
  },
  {
    id: "integrations",
    label: "Integrations & Custom Reports",
    href: "/integrations",
    icon: Plug,
    requiredPermissions: [
      "integrations.manage",
      "integrations.finance.export",
      "reports.custom.manage",
    ],
    availableInSprint1: true,
  },
  {
    id: "support-access",
    label: "Support Access",
    href: "/dashboard#support-access",
    icon: ShieldCheck,
    requiredPermissions: ["support_access.view"],
    availableInSprint1: true,
  },
  {
    id: "settings",
    label: "Builders & Settings",
    href: "/settings",
    icon: Settings,
    requiredPermissions: ["roles.view", "workflows.view", "org.edit"],
    availableInSprint1: true,
  },
];

export function filterNavForUser(me: AuthMe | null): NavItem[] {
  if (!me) return [];
  const permSet = new Set(me.permissions);
  const hasNonEmployeeRole = me.role_codes.some((c) => c !== "employee");
  return NAV_ITEMS.filter((item) => {
    if (item.requireNonSelfRoleForView && !hasNonEmployeeRole) {
      return false;
    }
    if (!item.requiredPermissions || item.requiredPermissions.length === 0) {
      return true;
    }
    return item.requiredPermissions.some((p) => permSet.has(p));
  });
}

export function Sidebar({
  me,
  collapsed,
  onToggleCollapse,
}: {
  me: AuthMe | null;
  collapsed: boolean;
  onToggleCollapse: () => void;
}) {
  const pathname = usePathname();
  const visibleItems = React.useMemo(() => filterNavForUser(me), [me]);

  return (
    <aside
      aria-label="Primary navigation"
      className={cn(
        "hidden md:flex flex-col border-r border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] transition-[width] duration-150",
        collapsed ? "w-16" : "w-60"
      )}
    >
      <div className="flex h-14 items-center justify-between border-b border-[var(--karya-border-default)] px-3.5">
        {!collapsed ? (
          <div className="flex min-w-0 items-center gap-2 overflow-hidden">
            <KaryaLogo href="/dashboard" className="h-8" />
          </div>
        ) : (
          <KaryaLogo href="/dashboard" className="h-7 w-7 object-cover object-left" />
        )}
        <button
          type="button"
          onClick={onToggleCollapse}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          className="rounded-[var(--karya-radius-sm)] p-1.5 text-[var(--karya-text-muted)] hover:bg-[var(--karya-bg-subtle)] hover:text-[var(--karya-text-primary)]"
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-2.5 py-3">
        {visibleItems.map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href;
          return (
            <Link
              key={item.id}
              href={item.href}
              title={collapsed ? item.label : undefined}
              className={cn(
                "flex h-9 items-center gap-2.5 rounded-[var(--karya-radius-sm)] px-2.5 text-[13px] font-medium transition-colors",
                active
                  ? "bg-[var(--karya-brand-soft)] text-[var(--karya-brand)]"
                  : "text-[var(--karya-text-secondary)] hover:bg-[var(--karya-bg-subtle)] hover:text-[var(--karya-text-primary)]"
              )}
            >
              <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
              {!collapsed && (
                <span className="flex flex-1 items-center justify-between truncate">
                  <span>{item.label}</span>
                  {!item.availableInSprint1 && (
                    <span className="rounded bg-[var(--karya-bg-subtle)] px-1.5 py-0.5 text-[10px] text-[var(--karya-text-muted)]">
                      Next
                    </span>
                  )}
                </span>
              )}
            </Link>
          );
        })}
      </nav>
    </aside>
  );
}
