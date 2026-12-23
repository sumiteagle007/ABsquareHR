"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Bell,
  Briefcase,
  Clock,
  Home,
  LogOut,
  Menu,
  Moon,
  Search,
  ShieldCheck,
  Sparkles,
  Sun,
  UserRound,
  X,
} from "lucide-react";
import { apiFetch } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { Sidebar } from "@/components/layout/sidebar";
import { MobileMenu } from "@/components/layout/mobile-menu";
import { KaryaLogo } from "@/components/brand/logo";
import { CommandPalette } from "@/components/layout/command-palette";
import { CopilotDrawer } from "@/components/layout/copilot-drawer";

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

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { token, me, isLoading, logout, switchWorkspace } = useAuth();
  const [collapsed, setCollapsed] = React.useState(false);
  const [paletteOpen, setPaletteOpen] = React.useState(false);
  const [copilotOpen, setCopilotOpen] = React.useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = React.useState(false);
  const [notifOpen, setNotifOpen] = React.useState(false);
  const [theme, setTheme] = React.useState<"light" | "dark">("light");

  React.useEffect(() => {
    if (!isLoading && !token) {
      router.replace("/login");
    }
  }, [isLoading, token, router]);

  React.useEffect(() => {
    const saved = window.localStorage.getItem("karyahr-theme");
    const initial = saved === "dark" ? "dark" : "light";
    setTheme(initial);
    document.documentElement.setAttribute("data-theme", initial);
  }, []);

  const toggleTheme = () => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    document.documentElement.setAttribute("data-theme", next);
    window.localStorage.setItem("karyahr-theme", next);
  };

  React.useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((prev) => !prev);
      } else if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "j") {
        e.preventDefault();
        setCopilotOpen((prev) => !prev);
      } else if (
        e.key === "[" &&
        !["INPUT", "TEXTAREA"].includes((e.target as HTMLElement)?.tagName)
      ) {
        setCollapsed((prev) => !prev);
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, []);

  const notifQ = useQuery({
    queryKey: ["notifications", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<NotificationFeed>("/notifications?limit=15", { token }),
    refetchInterval: 60000,
  });

  const readAllMut = useMutation({
    mutationFn: () => apiFetch("/notifications/read-all", { method: "POST", token }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const permSet = React.useMemo(() => new Set(me?.permissions ?? []), [me]);
  const mobileTabs = React.useMemo(() => {
    const allTabs: Array<{
      href: string;
      label: string;
      icon: React.ComponentType<{ className?: string }>;
      requiredPermissions?: string[];
    }> = [
      { href: "/dashboard", label: "Dashboard", icon: Home },
      { href: "/ess", label: "ESS & Policies", icon: UserRound },
      { href: "/od", label: "OD", icon: Briefcase, requiredPermissions: ["attendance.view"] },
      { href: "/attendance", label: "Attendance", icon: Clock, requiredPermissions: ["attendance.view"] },
    ];
    return allTabs.filter(
      (t) => !t.requiredPermissions || t.requiredPermissions.some((p) => permSet.has(p))
    );
  }, [permSet]);

  const unread = notifQ.data?.unread_count ?? 0;

  return (
    <div className="flex min-h-screen bg-[var(--karya-bg-canvas)] text-[var(--karya-text-primary)]">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-[var(--karya-brand)] focus:px-3 focus:py-2 focus:text-white"
      >
        Skip to main content
      </a>

      <Sidebar me={me} collapsed={collapsed} onToggleCollapse={() => setCollapsed((c) => !c)} />

      <div className="flex min-w-0 flex-1 flex-col pb-16 md:pb-0">
        <header className="sticky top-0 z-30 flex h-14 min-w-0 items-center gap-2 border-b border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] px-3 md:gap-3 md:px-6">
          <div className="flex min-w-0 flex-1 items-center gap-2 md:gap-3">
            <button
              type="button"
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-[var(--karya-radius-sm)] text-[var(--karya-text-primary)] md:hidden"
              aria-label={mobileMenuOpen ? "Close menu" : "Open menu"}
              aria-expanded={mobileMenuOpen}
              onClick={() => setMobileMenuOpen((open) => !open)}
            >
              {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <span className="shrink-0 md:hidden">
              <KaryaLogo href="/dashboard" className="h-8" />
            </span>
            <span className="min-w-0 truncate text-[13px] font-medium text-[var(--karya-text-secondary)]">
              {me ? `${me.tenant_name}` : "KaryaHR"}
            </span>
          </div>

          <button
            type="button"
            onClick={() => setPaletteOpen(true)}
            aria-label="Search employees, policies, reports"
            className="hidden h-9 min-w-[11rem] w-[min(100%,23rem)] max-w-[23rem] shrink items-center gap-2 overflow-hidden rounded-[var(--karya-radius-sm)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-canvas)] px-3 text-left text-[13px] leading-none text-[var(--karya-text-muted)] hover:border-[var(--karya-border-strong)] sm:flex"
          >
            <Search className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span className="min-w-0 flex-1 truncate whitespace-nowrap">
              Search employees, policies, reports...
            </span>
            <kbd className="hidden shrink-0 whitespace-nowrap rounded border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] px-1.5 py-0.5 font-mono text-[11px] leading-none lg:inline">
              Ctrl K
            </kbd>
          </button>

          <div className="relative flex shrink-0 items-center gap-1 sm:gap-2.5">
            {me && me.workspaces.length > 1 && (
              <select
                aria-label="Switch workspace"
                value={me.tenant_id}
                onChange={(e) => void switchWorkspace(e.target.value)}
                className="h-9 rounded-[var(--karya-radius-sm)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] px-2 text-[13px]"
              >
                {me.workspaces.map((ws) => (
                  <option key={ws.tenant_id} value={ws.tenant_id}>
                    {ws.tenant_name}
                  </option>
                ))}
              </select>
            )}

            {permSet.has("ai.copilot.use") && (
              <button
                type="button"
                aria-label="Open AI HR Co-Pilot (Ctrl+J)"
                onClick={() => setCopilotOpen(true)}
                className="hidden h-9 items-center gap-1.5 rounded-[var(--karya-radius-sm)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-subtle)] px-2.5 text-[12.5px] font-medium text-[var(--karya-brand)] hover:border-[var(--karya-brand)] sm:flex"
              >
                <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                <span className="hidden xl:inline">AI Co-Pilot</span>
              </button>
            )}

            <button
              type="button"
              aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
              onClick={toggleTheme}
              className="hidden h-9 w-9 items-center justify-center rounded-[var(--karya-radius-sm)] text-[var(--karya-text-secondary)] hover:bg-[var(--karya-bg-subtle)] sm:flex"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            <button
              type="button"
              aria-label="Notifications"
              onClick={() => setNotifOpen((v) => !v)}
              className="relative flex h-9 w-9 items-center justify-center rounded-[var(--karya-radius-sm)] text-[var(--karya-text-secondary)] hover:bg-[var(--karya-bg-subtle)]"
            >
              <Bell className="h-4 w-4" />
              {unread > 0 && (
                <span className="absolute right-1 top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-[#DC2626] px-1 text-[10px] font-semibold text-white">
                  {unread > 9 ? "9+" : unread}
                </span>
              )}
            </button>

            {notifOpen && (
              <div className="absolute right-0 top-12 z-50 w-80 rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] shadow-lg">
                <div className="flex items-center justify-between border-b border-[var(--karya-border-default)] px-3.5 py-2.5">
                  <span className="text-[13px] font-semibold">Notifications</span>
                  {unread > 0 && (
                    <button
                      type="button"
                      onClick={() => readAllMut.mutate()}
                      className="text-[12px] text-[var(--karya-brand)] hover:underline"
                    >
                      Mark all read
                    </button>
                  )}
                </div>
                <div className="max-h-72 divide-y divide-[var(--karya-border-default)] overflow-y-auto">
                  {(notifQ.data?.items ?? []).length === 0 ? (
                    <div className="p-4 text-center text-[12px] text-[var(--karya-text-muted)]">
                      You are all caught up.
                    </div>
                  ) : (
                    (notifQ.data?.items ?? []).map((n) => (
                      <div
                        key={n.id}
                        className={`px-3.5 py-2.5 text-[12px] ${
                          n.read_at ? "opacity-70" : "bg-[var(--karya-brand-soft)]/30"
                        }`}
                      >
                        <div className="font-medium text-[var(--karya-text-primary)]">{n.title}</div>
                        <div className="mt-0.5 text-[var(--karya-text-secondary)]">{n.body}</div>
                      </div>
                    ))
                  )}
                </div>
              </div>
            )}

            {me && (
              <div className="hidden items-center gap-2 xl:flex">
                <span className="max-w-[10rem] truncate text-[13px] font-medium text-[var(--karya-text-primary)]">
                  {me.full_name}
                </span>
                {me.mfa_enabled && (
                  <span title="MFA Enabled">
                    <ShieldCheck
                      className="h-4 w-4 text-[var(--karya-success-fg)]"
                      aria-label="MFA Enabled"
                    />
                  </span>
                )}
              </div>
            )}

            <button
              type="button"
              onClick={() => void logout()}
              aria-label="Sign out"
              className="inline-flex h-9 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-[var(--karya-radius-sm)] px-2 text-[13px] font-medium text-[var(--karya-text-secondary)] hover:bg-[var(--karya-bg-subtle)] hover:text-[var(--karya-text-primary)]"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              <span className="hidden sm:inline">Sign out</span>
            </button>
          </div>
        </header>

        <MobileMenu
          me={me}
          open={mobileMenuOpen}
          onClose={() => setMobileMenuOpen(false)}
          onLogout={() => void logout()}
        />

        <main id="main-content" className="mx-auto w-full min-w-0 max-w-[1440px] flex-1 p-4 md:p-6">
          {children}
        </main>
      </div>

      {/* Mobile PWA Bottom Tab Bar (375px+: Home • Punch • Leave • Pay • More) */}
      <nav
        aria-label="Mobile navigation"
        className="fixed bottom-0 left-0 right-0 z-40 flex h-14 items-center justify-around border-t border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] md:hidden"
      >
        {mobileTabs.map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={`flex min-h-[44px] min-w-[44px] flex-col items-center justify-center gap-0.5 text-[11px] font-medium ${
                active ? "text-[var(--karya-brand)]" : "text-[var(--karya-text-secondary)]"
              }`}
            >
              <Icon className="h-4 w-4" aria-hidden="true" />
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>

      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} me={me} />
      {permSet.has("ai.copilot.use") && (
        <CopilotDrawer open={copilotOpen} onClose={() => setCopilotOpen(false)} />
      )}
    </div>
  );
}
