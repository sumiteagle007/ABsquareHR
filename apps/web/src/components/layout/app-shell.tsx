"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQuery, useQueryClient, useMutation } from "@tanstack/react-query";
import {
  Bell,
  CalendarX,
  ChartLineUp,
  Coffee,
  DotsThree,
  FingerprintSimple,
  House,
  Key,
  List,
  MagnifyingGlass,
  Moon,
  SignOut,
  Sparkle,
  Sun,
  X,
} from "@phosphor-icons/react";
import { apiFetch } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { Sidebar } from "@/components/layout/sidebar";
import { MobileMenu } from "@/components/layout/mobile-menu";
import { BrandLogo } from "@/components/brand/logo";
import { Button } from "@/components/ui/button";
import { CommandPalette } from "@/components/layout/command-palette";
import { CopilotDrawer } from "@/components/layout/copilot-drawer";
import { hasTeamLeadAccess, navLabelForPath, pathRequiresTeamLead } from "@/config/navigation";
import { formatRoleList } from "@/lib/format-label";

interface NotificationFeed {
  items: Array<{
    id: string;
    title: string;
    body: string;
    read_at: string | null;
    created_at: string;
  }>;
  unread_count: number;
}

interface TodayAttendance {
  last_punch_type: "in" | "out" | null;
  shift_name: string | null;
}

interface BreakToday {
  active_break: { started_at: string } | null;
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { token, me, isLoading, logout, switchWorkspace, switchAccount } = useAuth();
  const [collapsed, setCollapsed] = React.useState(false);
  const [paletteOpen, setPaletteOpen] = React.useState(false);
  const [copilotOpen, setCopilotOpen] = React.useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = React.useState(false);
  const [notifOpen, setNotifOpen] = React.useState(false);
  const [profileOpen, setProfileOpen] = React.useState(false);
  const [theme, setTheme] = React.useState<"light" | "dark">("dark");
  const profileMenuRef = React.useRef<HTMLDivElement>(null);
  const notifMenuRef = React.useRef<HTMLDivElement>(null);

  React.useEffect(() => {
    if (!isLoading && !token) {
      router.replace("/login");
    }
  }, [isLoading, token, router]);

  React.useEffect(() => {
    if (!isLoading && me && pathRequiresTeamLead(pathname) && !hasTeamLeadAccess(me)) {
      router.replace("/dashboard");
    }
  }, [isLoading, me, pathname, router]);

  React.useEffect(() => {
    const saved = window.localStorage.getItem("absquarehr-theme");
    const initial = saved === "light" ? "light" : "dark";
    setTheme(initial);
    document.documentElement.setAttribute("data-theme", initial);
    if (window.innerWidth >= 768 && window.innerWidth < 1024) {
      setCollapsed(true);
    }
  }, []);

  const toggleTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.setAttribute("data-theme", next);
    window.localStorage.setItem("absquarehr-theme", next);
    setProfileOpen(false);
  };

  React.useEffect(() => {
    if (!profileOpen && !notifOpen) return;
    const onPointer = (event: MouseEvent) => {
      const target = event.target as Node;
      if (profileOpen && profileMenuRef.current && !profileMenuRef.current.contains(target)) {
        setProfileOpen(false);
      }
      if (notifOpen && notifMenuRef.current && !notifMenuRef.current.contains(target)) {
        setNotifOpen(false);
      }
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setProfileOpen(false);
        setNotifOpen(false);
      }
    };
    window.addEventListener("mousedown", onPointer);
    window.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("mousedown", onPointer);
      window.removeEventListener("keydown", onKey);
    };
  }, [profileOpen, notifOpen]);

  React.useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((prev) => !prev);
      } else if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "j") {
        e.preventDefault();
        if (hasTeamLeadAccess(me)) setCopilotOpen((prev) => !prev);
      } else if (
        e.key === "[" &&
        !["INPUT", "TEXTAREA"].includes((e.target as HTMLElement)?.tagName)
      ) {
        setCollapsed((prev) => !prev);
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, [me]);

  const notifQ = useQuery({
    queryKey: ["notifications", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<NotificationFeed>("/notifications?limit=15", { token }),
    refetchInterval: 60000,
  });

  const permSet = React.useMemo(() => new Set(me?.permissions ?? []), [me]);

  const inboxQ = useQuery({
    queryKey: ["inbox-count", me?.tenant_id],
    enabled: Boolean(
      token &&
        [
          "leave.approve",
          "attendance.approve",
          "payroll.run.approve",
          "expense.approve",
          "emp.approve",
          "exit.approve",
          "recruitment.approve",
          "performance.approve",
        ].some((permission) => permSet.has(permission))
    ),
    queryFn: () => apiFetch<{ total: number }>("/inbox", { token }),
    refetchInterval: 60000,
  });

  const attendanceQ = useQuery({
    queryKey: ["shell-attendance", me?.tenant_id, me?.employee_id],
    enabled: Boolean(token && me?.employee_id),
    queryFn: () => apiFetch<TodayAttendance>("/attendance/today", { token }),
    refetchInterval: 60000,
  });

  const breaksQ = useQuery({
    queryKey: ["shell-breaks", me?.tenant_id, me?.employee_id],
    enabled: Boolean(token && me?.employee_id),
    queryFn: () => apiFetch<BreakToday>("/attendance/breaks/today", { token }),
    refetchInterval: 30000,
  });

  const readAllMut = useMutation({
    mutationFn: () => apiFetch("/notifications/read-all", { method: "POST", token }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const unread = notifQ.data?.unread_count ?? 0;
  const inboxCount = inboxQ.data?.total ?? 0;
  const onBreak = Boolean(breaksQ.data?.active_break);
  const punchedIn = attendanceQ.data?.last_punch_type === "in";
  const liveLabel = onBreak
    ? "On break"
    : punchedIn
      ? attendanceQ.data?.shift_name
        ? `On shift · ${attendanceQ.data.shift_name}`
        : "Punched in"
      : null;

  const mobileTabs = React.useMemo(() => {
    const third = permSet.has("attendance.view")
      ? { href: "/breaks", label: "Breaks", icon: Coffee }
      : permSet.has("production.view")
        ? { href: "/production", label: "Production", icon: ChartLineUp }
        : { href: "/ess", label: "Policies", icon: List };
    return [
      { href: "/dashboard", label: "Home", icon: House },
      ...(permSet.has("attendance.view")
        ? [{ href: "/attendance", label: "Attendance", icon: FingerprintSimple }]
        : []),
      third,
      ...(permSet.has("leave.view") ? [{ href: "/leave", label: "Leave", icon: CalendarX }] : []),
    ].slice(0, 4);
  }, [permSet]);

  return (
    <div className="flex min-h-screen bg-transparent text-[var(--text-primary)]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-[var(--accent)] focus:px-4 focus:py-2 focus:text-white"
      >
        Skip to main content
      </a>

      <Sidebar
        me={me}
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((value) => !value)}
        inboxCount={inboxCount}
      />

      <div className="flex min-w-0 flex-1 flex-col pb-[calc(4rem+env(safe-area-inset-bottom))] md:pb-0">
        <header className="glass-2 sticky top-0 z-30 flex h-16 min-w-0 items-center gap-2 border-x-0 border-t-0 px-4 md:gap-4 md:px-6">
          <div className="flex min-w-0 items-center gap-2">
            <button
              type="button"
              className="inline-flex h-12 w-12 shrink-0 items-center justify-center rounded-lg text-[var(--text-primary)] md:hidden"
              aria-label={mobileMenuOpen ? "Close menu" : "Open menu"}
              aria-expanded={mobileMenuOpen}
              onClick={() => setMobileMenuOpen((open) => !open)}
            >
              {mobileMenuOpen ? <X size={24} /> : <List size={24} />}
            </button>
            <span className="shrink-0 md:hidden">
              <BrandLogo href="/dashboard" className="h-8" />
            </span>
            <p className="type-body hidden min-w-0 truncate font-medium text-[var(--text-secondary)] md:block">
              {navLabelForPath(pathname)}
            </p>
          </div>

          <button
            type="button"
            onClick={() => setPaletteOpen(true)}
            aria-label="Search pages, employees, actions"
            className="type-body hidden h-10 min-w-[11rem] w-[min(100%,23rem)] max-w-[23rem] shrink items-center gap-2 overflow-hidden rounded-lg border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] px-4 text-left text-[var(--text-muted)] transition-[background-color,border-color] duration-ui ease-ui hover:border-[var(--glass-1-border-hover)] hover:bg-[var(--glass-1-fill-hover)] sm:flex"
          >
            <MagnifyingGlass size={16} aria-hidden="true" />
            <span className="min-w-0 flex-1 truncate whitespace-nowrap">
              Search pages, employees, actions...
            </span>
            <kbd className="type-caption hidden shrink-0 whitespace-nowrap rounded border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] px-2 py-1 font-mono lg:inline">
              Ctrl K
            </kbd>
          </button>

          <div className="relative ml-auto flex shrink-0 items-center gap-1 sm:gap-2">
            {liveLabel && (
              <Link
                href={onBreak ? "/breaks" : "/attendance"}
                className="type-caption hidden h-10 items-center rounded-full bg-[var(--accent-soft)] px-4 text-[var(--text-primary)] sm:inline-flex"
              >
                {liveLabel}
              </Link>
            )}

            {me && (me.accounts?.length ?? 0) > 1 && (
              <select
                aria-label="Switch account"
                value={me.active_role ?? me.accounts?.[0]?.role_code ?? ""}
                onChange={(e) => void switchAccount(e.target.value)}
                className="type-body hidden h-10 rounded-lg border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] px-2 lg:block"
              >
                {me.accounts?.map((account) => (
                  <option key={account.role_code} value={account.role_code}>
                    {account.label}
                  </option>
                ))}
              </select>
            )}

            {me?.platform_session && (
              <Button
                variant="outline"
                size="sm"
                onClick={() => router.push("/platform")}
              >
                Platform console
              </Button>
            )}

            {me && !me.platform_session && me.workspaces.length > 1 && (
              <select
                aria-label="Switch workspace"
                value={me.tenant_id}
                onChange={(e) => void switchWorkspace(e.target.value)}
                className="type-body hidden h-10 rounded-lg border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] px-2 lg:block"
              >
                {me.workspaces.map((ws) => (
                  <option key={ws.tenant_id} value={ws.tenant_id}>
                    {ws.tenant_name}
                  </option>
                ))}
              </select>
            )}

            {permSet.has("ai.copilot.use") && hasTeamLeadAccess(me) && (
              <button
                type="button"
                aria-label="Open AI HR Co-Pilot (Ctrl+J)"
                onClick={() => setCopilotOpen(true)}
                className="type-body hidden h-10 items-center gap-2 rounded-lg border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] px-4 font-medium text-[var(--text-primary)] transition-[background-color,border-color] duration-ui ease-ui hover:border-[var(--glass-1-border-hover)] hover:bg-[var(--glass-1-fill-hover)] sm:flex"
              >
                <Sparkle size={16} aria-hidden="true" />
                <span className="hidden xl:inline">AI Co-Pilot</span>
              </button>
            )}

            <div className="relative" ref={notifMenuRef}>
            <button
              type="button"
              aria-label="Notifications"
              onClick={() => {
                setNotifOpen((value) => !value);
                setProfileOpen(false);
              }}
              className="relative flex h-12 w-12 items-center justify-center rounded-lg text-[var(--text-secondary)] transition-[background-color,color] duration-ui ease-ui hover:bg-[var(--glass-1-fill-hover)] hover:text-[var(--text-primary)] md:h-10 md:w-10"
            >
              <Bell size={20} />
              {unread > 0 && (
                <span className="type-caption absolute right-1 top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-[#9f1d1d] px-1 text-white">
                  {unread > 9 ? "9+" : unread}
                </span>
              )}
            </button>

            {notifOpen && (
              <div className="glass-overlay absolute right-0 top-12 z-50 w-80 rounded-2xl">
                <div className="flex items-center justify-between border-b border-[var(--glass-2-border)] px-4 py-4">
                  <span className="type-heading">Notifications</span>
                  {unread > 0 && (
                    <button
                      type="button"
                      onClick={() => readAllMut.mutate()}
                      className="type-caption text-[var(--accent-text)] hover:underline"
                    >
                      Mark all read
                    </button>
                  )}
                </div>
                <div className="max-h-72 divide-y divide-[var(--absquare-border-default)] overflow-y-auto">
                  {(notifQ.data?.items ?? []).length === 0 ? (
                    <div className="type-caption p-4 text-center text-[var(--text-muted)]">
                      You are all caught up.
                    </div>
                  ) : (
                    (notifQ.data?.items ?? []).map((item) => (
                      <div
                        key={item.id}
                        className={`bg-[var(--glass-overlay)] px-4 py-4 ${
                          item.read_at ? "opacity-70" : "border-l-2 border-[var(--accent)]"
                        }`}
                      >
                        <div className="type-body font-medium text-[var(--text-primary)]">{item.title}</div>
                        <div className="type-caption mt-1 text-[var(--text-secondary)]">{item.body}</div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}
            </div>

            {me && (
              <div className="relative" ref={profileMenuRef}>
                <button
                  type="button"
                  aria-label="Open profile menu"
                  aria-expanded={profileOpen}
                  onClick={() => {
                    setProfileOpen((value) => !value);
                    setNotifOpen(false);
                  }}
                  className="inline-flex h-12 items-center gap-2 rounded-lg px-2 transition-[background-color] duration-ui ease-ui hover:bg-[var(--glass-1-fill-hover)] md:h-10"
                >
                  <span className="type-caption flex h-8 w-8 items-center justify-center rounded-full bg-[var(--accent-soft)] text-[var(--text-primary)]">
                    {me.full_name
                      .split(/\s+/)
                      .slice(0, 2)
                      .map((part) => part[0]?.toUpperCase() ?? "")
                      .join("")}
                  </span>
                  <span className="type-body hidden max-w-[9rem] truncate font-medium xl:inline">
                    {me.full_name}
                  </span>
                </button>
                {profileOpen && (
                  <div className="glass-overlay absolute right-0 top-12 z-50 w-56 rounded-2xl p-2">
                    <p className="type-body px-2 py-1 font-medium">{me.full_name}</p>
                    <p className="type-caption px-2 pb-2 text-[var(--text-muted)]">
                      {formatRoleList(me.role_codes)}
                    </p>
                    {(me.accounts?.length ?? 0) > 1 &&
                      me.accounts?.map((account) => (
                        <button
                          key={account.role_code}
                          type="button"
                          onClick={() => void switchAccount(account.role_code)}
                          className="type-body flex min-h-12 w-full items-center gap-2 rounded-lg px-2 hover:bg-[var(--glass-1-fill-hover)]"
                        >
                          {account.role_code === me.active_role ? "Using " : "Switch to "}
                          {account.label}
                        </button>
                      ))}
                    <Link
                      href="/account/password"
                      onClick={() => setProfileOpen(false)}
                      className="type-body flex min-h-12 w-full items-center gap-2 rounded-lg px-2 hover:bg-[var(--glass-1-fill-hover)]"
                    >
                      <Key size={16} />
                      Change password
                    </Link>
                    <button
                      type="button"
                      onClick={toggleTheme}
                      className="type-body flex min-h-12 w-full items-center gap-2 rounded-lg px-2 hover:bg-[var(--glass-1-fill-hover)]"
                    >
                      {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
                      {theme === "dark" ? "Light theme" : "Dark theme"}
                    </button>
                    <button
                      type="button"
                      onClick={() => void logout()}
                      className="type-body flex min-h-12 w-full items-center gap-2 rounded-lg px-2 text-[var(--danger-fg)] hover:bg-[var(--glass-1-fill-hover)]"
                    >
                      <SignOut size={16} />
                      Sign out
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
        </header>

        <MobileMenu
          me={me}
          open={mobileMenuOpen}
          onClose={() => setMobileMenuOpen(false)}
          onLogout={() => void logout()}
        />

        <main id="main-content" className="mx-auto w-full min-w-0 max-w-[1440px] flex-1 p-4 md:p-6 lg:p-8">
          {children}
        </main>
      </div>

      <nav
        aria-label="Mobile navigation"
        className="glass-2 fixed bottom-0 left-0 right-0 z-40 flex items-center justify-around border-x-0 border-b-0 pb-[env(safe-area-inset-bottom)] md:hidden"
      >
        {mobileTabs.map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`type-caption flex min-h-12 min-w-12 flex-col items-center justify-center gap-1 px-2 py-2 ${
                active ? "text-[var(--text-primary)]" : "text-[var(--text-secondary)]"
              }`}
            >
              <Icon size={20} aria-hidden="true" />
              <span>{item.label}</span>
            </Link>
          );
        })}
        <button
          type="button"
          onClick={() => setMobileMenuOpen(true)}
          className="type-caption flex min-h-12 min-w-12 flex-col items-center justify-center gap-1 px-2 py-2 text-[var(--text-secondary)]"
        >
          <DotsThree size={20} weight="bold" aria-hidden="true" />
          <span>More</span>
        </button>
      </nav>

      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} me={me} />
      {permSet.has("ai.copilot.use") && hasTeamLeadAccess(me) && (
        <CopilotDrawer open={copilotOpen} onClose={() => setCopilotOpen(false)} />
      )}
    </div>
  );
}
