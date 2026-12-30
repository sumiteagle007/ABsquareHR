import type { ComponentType } from "react";
import {
  Buildings,
  CalendarX,
  ChartBar,
  ChartLineUp,
  ClockClockwise,
  Coffee,
  CurrencyInr,
  FileText,
  FingerprintSimple,
  GearSix,
  IdentificationCard,
  MapPinLine,
  Plugs,
  ReadCvLogo,
  Receipt,
  ShieldCheck,
  Sparkle,
  SquaresFour,
  SunHorizon,
  Target,
  Tray,
  TreeStructure,
  UserMinus,
  UsersThree,
} from "@phosphor-icons/react";
import type { AuthMe } from "@/lib/auth-context";
import type { IconDomain } from "@/components/ui/icon-badge";

export type NavIcon = ComponentType<{
  className?: string;
  size?: number | string;
  weight?: "thin" | "light" | "regular" | "bold" | "fill" | "duotone";
}>;

export interface NavItem {
  id: string;
  label: string;
  href: string;
  icon: NavIcon;
  group: string;
  domain: IconDomain;
  requiredPermissions?: string[];
  requireNonSelfRoleForView?: boolean;
  requiresTeamLead?: boolean;
  ownerOrAdminOnly?: boolean;
  availableInSprint1?: boolean;
}

const TEAM_LEAD_PATHS = [
  "/recruitment",
  "/onboarding",
  "/expenses",
  "/exits",
  "/reports",
  "/ai",
  "/integrations",
  "/settings",
];

export function hasTeamLeadAccess(me: AuthMe | null): boolean {
  if (!me) return false;
  return me.role_codes.some((code) => code !== "employee");
}

export function pathRequiresTeamLead(pathname: string): boolean {
  return TEAM_LEAD_PATHS.some((path) => pathname === path || pathname.startsWith(`${path}/`));
}

export const NAV_ITEMS: NavItem[] = [
  {
    id: "dashboard",
    label: "Dashboard",
    href: "/dashboard",
    icon: SquaresFour,
    group: "Core",
    domain: "core",
    availableInSprint1: true,
  },
  {
    id: "inbox",
    label: "Task Inbox",
    href: "/inbox",
    icon: Tray,
    group: "Core",
    domain: "core",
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
    icon: Buildings,
    group: "Core",
    domain: "core",
    requiredPermissions: ["org.create", "org.edit"],
    availableInSprint1: true,
  },
  {
    id: "employees",
    label: "Employees",
    href: "/employees",
    icon: UsersThree,
    group: "Core",
    domain: "core",
    requiredPermissions: ["emp.view", "emp.create", "emp.edit"],
    requireNonSelfRoleForView: true,
    availableInSprint1: true,
  },
  {
    id: "org-chart",
    label: "Org Chart",
    href: "/org-chart",
    icon: TreeStructure,
    group: "Core",
    domain: "core",
    requiredPermissions: ["org.view"],
    availableInSprint1: true,
  },
  {
    id: "recruitment",
    label: "Recruitment & ATS",
    href: "/recruitment",
    icon: ReadCvLogo,
    group: "Talent",
    domain: "talent",
    requiredPermissions: [
      "recruitment.view",
      "recruitment.create",
      "recruitment.feedback",
      "recruitment.referral",
    ],
    requiresTeamLead: true,
    availableInSprint1: true,
  },
  {
    id: "onboarding",
    label: "Onboarding & Assets",
    href: "/onboarding",
    icon: IdentificationCard,
    group: "Talent",
    domain: "talent",
    requiredPermissions: ["emp.create", "emp.edit"],
    requireNonSelfRoleForView: true,
    requiresTeamLead: true,
    availableInSprint1: true,
  },
  {
    id: "attendance",
    label: "Attendance",
    href: "/attendance",
    icon: FingerprintSimple,
    group: "Time",
    domain: "time",
    requiredPermissions: ["attendance.view"],
    availableInSprint1: true,
  },
  {
    id: "shifts",
    label: "Shifts & Rosters",
    href: "/shifts",
    icon: ClockClockwise,
    group: "Time",
    domain: "time",
    requiredPermissions: ["attendance.edit"],
    availableInSprint1: true,
  },
  {
    id: "od",
    label: "OD",
    href: "/od",
    icon: MapPinLine,
    group: "Time",
    domain: "time",
    requiredPermissions: ["attendance.view"],
    availableInSprint1: true,
  },
  {
    id: "breaks",
    label: "Breaks",
    href: "/breaks",
    icon: Coffee,
    group: "Time",
    domain: "absence",
    requiredPermissions: ["attendance.view"],
    availableInSprint1: true,
  },
  {
    id: "holidays",
    label: "Holiday List",
    href: "/holidays",
    icon: SunHorizon,
    group: "Time",
    domain: "absence",
    requiredPermissions: ["attendance.view"],
    availableInSprint1: true,
  },
  {
    id: "leave",
    label: "Leave",
    href: "/leave",
    icon: CalendarX,
    group: "Time",
    domain: "absence",
    requiredPermissions: ["leave.view"],
    availableInSprint1: true,
  },
  {
    id: "production",
    label: "Production",
    href: "/production",
    icon: ChartLineUp,
    group: "Operations",
    domain: "ops",
    requiredPermissions: ["production.view"],
    availableInSprint1: true,
  },
  {
    id: "payroll",
    label: "Payroll",
    href: "/payroll",
    icon: CurrencyInr,
    group: "Operations",
    domain: "ops",
    requiredPermissions: ["payroll.run.view", "payroll.payslip.self"],
    availableInSprint1: true,
  },
  {
    id: "performance",
    label: "Performance & OKRs",
    href: "/performance",
    icon: Target,
    group: "Operations",
    domain: "ops",
    requiredPermissions: ["performance.view", "performance.cycle.manage"],
    availableInSprint1: true,
  },
  {
    id: "expenses",
    label: "Expenses",
    href: "/expenses",
    icon: Receipt,
    group: "Operations",
    domain: "ops",
    requiredPermissions: ["expense.view", "expense.create"],
    requiresTeamLead: true,
    availableInSprint1: true,
  },
  {
    id: "ess",
    label: "ESS & Policies",
    href: "/ess",
    icon: FileText,
    group: "Operations",
    domain: "ops",
    availableInSprint1: true,
  },
  {
    id: "exits",
    label: "Exits & F&F",
    href: "/exits",
    icon: UserMinus,
    group: "Operations",
    domain: "ops",
    requiredPermissions: ["exit.view", "exit.self.resign", "exit.create"],
    requiresTeamLead: true,
    availableInSprint1: true,
  },
  {
    id: "reports",
    label: "Reports",
    href: "/reports",
    icon: ChartBar,
    group: "Operations",
    domain: "ops",
    requiredPermissions: ["reports.view"],
    requiresTeamLead: true,
    availableInSprint1: true,
  },
  {
    id: "ai",
    label: "AI Co-Pilot & Analytics",
    href: "/ai",
    icon: Sparkle,
    group: "Operations",
    domain: "ops",
    requiredPermissions: ["ai.copilot.use"],
    requiresTeamLead: true,
    availableInSprint1: true,
  },
  {
    id: "integrations",
    label: "Integrations & Custom Reports",
    href: "/integrations",
    icon: Plugs,
    group: "Admin",
    domain: "ops",
    requiredPermissions: [
      "integrations.manage",
      "integrations.finance.export",
      "reports.custom.manage",
    ],
    requiresTeamLead: true,
    availableInSprint1: true,
  },
  {
    id: "support-access",
    label: "Support Access",
    href: "/settings#support-access",
    icon: ShieldCheck,
    group: "Admin",
    domain: "ops",
    requiredPermissions: ["support_access.view"],
    requiresTeamLead: true,
    availableInSprint1: true,
  },
  {
    id: "settings",
    label: "Builders & Settings",
    href: "/settings",
    icon: GearSix,
    group: "Admin",
    domain: "ops",
    requiredPermissions: ["roles.view", "workflows.view", "org.edit"],
    requiresTeamLead: true,
    availableInSprint1: true,
  },
];

export function filterNavForUser(me: AuthMe | null): NavItem[] {
  if (!me) return [];
  const permSet = new Set(me.permissions);
  const hasNonEmployeeRole = me.role_codes.some((code) => code !== "employee");
  return NAV_ITEMS.filter((item) => {
    if (item.requireNonSelfRoleForView && !hasNonEmployeeRole) {
      return false;
    }
    if (item.requiresTeamLead && !hasTeamLeadAccess(me)) {
      return false;
    }
    if (!item.requiredPermissions || item.requiredPermissions.length === 0) {
      return true;
    }
    return item.requiredPermissions.some((permission) => permSet.has(permission));
  });
}

export function navLabelForPath(pathname: string): string {
  const match = NAV_ITEMS.find((item) => item.href === pathname);
  if (match) return match.label;
  if (pathname.startsWith("/employees/")) return "Employee Profile";
  return "Workspace";
}
