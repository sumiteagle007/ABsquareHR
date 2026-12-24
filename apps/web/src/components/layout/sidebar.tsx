"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { CaretLeft, CaretRight } from "@phosphor-icons/react";
import { cn } from "@/lib/utils";
import type { AuthMe } from "@/lib/auth-context";
import { BrandLogo } from "@/components/brand/logo";
import { IconBadge } from "@/components/ui/icon-badge";
import { filterNavForUser, NAV_ITEMS, type NavItem } from "@/config/navigation";

export { filterNavForUser, NAV_ITEMS, type NavItem };

export function Sidebar({
  me,
  collapsed,
  onToggleCollapse,
  inboxCount = 0,
}: {
  me: AuthMe | null;
  collapsed: boolean;
  onToggleCollapse: () => void;
  inboxCount?: number;
}) {
  const pathname = usePathname();
  const visibleItems = React.useMemo(() => filterNavForUser(me), [me]);
  const groups = React.useMemo(() => {
    const order: string[] = [];
    const map = new Map<string, NavItem[]>();
    for (const item of visibleItems) {
      if (!map.has(item.group)) {
        map.set(item.group, []);
        order.push(item.group);
      }
      map.get(item.group)?.push(item);
    }
    return order.map((group) => ({ group, items: map.get(group) ?? [] }));
  }, [visibleItems]);

  return (
    <aside
      aria-label="Primary navigation"
      className={cn(
        "hidden flex-col border-r border-[var(--absquare-border-default)] bg-[var(--absquare-bg-surface)] transition-[width] duration-150 md:flex",
        collapsed ? "w-[4.5rem]" : "w-[17.5rem]"
      )}
    >
      <div className="flex h-14 items-center justify-between border-b border-[var(--absquare-border-default)] px-3">
        {!collapsed ? (
          <div className="flex min-w-0 items-center gap-2 overflow-hidden">
            <BrandLogo href="/dashboard" className="h-8" />
          </div>
        ) : (
          <BrandLogo href="/dashboard" compact />
        )}
        <button
          type="button"
          onClick={onToggleCollapse}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          className="inline-flex h-9 w-9 items-center justify-center rounded-lg text-[var(--absquare-text-muted)] hover:bg-[var(--absquare-bg-subtle)] hover:text-[var(--absquare-text-primary)]"
        >
          {collapsed ? <CaretRight size={16} /> : <CaretLeft size={16} />}
        </button>
      </div>

      <nav className="flex-1 space-y-4 overflow-y-auto px-2 py-3">
        {groups.map(({ group, items }) => (
          <div key={group}>
            {!collapsed && (
              <p className="mb-1 px-2 text-[11px] font-semibold uppercase tracking-wide text-[var(--absquare-text-muted)]">
                {group}
              </p>
            )}
            <div className="space-y-1">
              {items.map((item) => {
                const Icon = item.icon;
                const hrefPath = item.href.split("#")[0];
                const active = pathname === hrefPath;
                return (
                  <Link
                    key={item.id}
                    href={item.href}
                    title={item.label}
                    aria-label={item.label}
                    className={cn(
                      "relative flex min-h-11 items-center gap-2.5 rounded-lg px-2 text-[13px] transition-colors",
                      collapsed && "justify-center px-0",
                      active
                        ? "bg-[var(--absquare-brand-soft)] font-semibold text-[var(--absquare-brand)]"
                        : "font-medium text-[var(--absquare-text-secondary)] hover:bg-[var(--absquare-bg-subtle)] hover:text-[var(--absquare-text-primary)]"
                    )}
                  >
                    {active && (
                      <span
                        className="absolute bottom-2 left-0 top-2 w-[3px] rounded-full bg-[var(--absquare-brand)]"
                        aria-hidden="true"
                      />
                    )}
                    <IconBadge domain={item.domain} size="nav" active={active} className={cn(!active && "transition-transform hover:scale-[1.06]")}>
                      <Icon size={18} weight="duotone" aria-hidden="true" />
                    </IconBadge>
                    {!collapsed && (
                      <span className="flex min-w-0 flex-1 items-center justify-between gap-2">
                        <span className="truncate">{item.label}</span>
                        {item.id === "inbox" && inboxCount > 0 && (
                          <span className="rounded-full bg-[var(--absquare-brand)] px-1.5 py-0.5 text-[10px] font-semibold text-white tabular-nums">
                            {inboxCount > 99 ? "99+" : inboxCount}
                          </span>
                        )}
                      </span>
                    )}
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>
    </aside>
  );
}
