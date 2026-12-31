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
        "glass-1 hidden flex-col rounded-none border-y-0 border-l-0 transition-[width] duration-ui ease-ui md:flex",
        collapsed ? "w-16" : "w-72"
      )}
    >
      <div className="flex h-16 items-center justify-between border-b border-[var(--glass-1-border)] px-4">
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
          className="inline-flex h-10 w-10 items-center justify-center rounded-lg text-[var(--text-muted)] transition-[background-color,color] duration-ui ease-ui hover:bg-[var(--glass-1-fill-hover)] hover:text-[var(--text-primary)]"
        >
          {collapsed ? <CaretRight size={16} /> : <CaretLeft size={16} />}
        </button>
      </div>

      <nav className="flex-1 space-y-6 overflow-y-auto px-2 py-4">
        {groups.map(({ group, items }) => (
          <div key={group}>
            {!collapsed && (
              <p className="type-caption mb-2 px-2 uppercase text-[var(--text-muted)]">
                {group}
              </p>
            )}
            <div className="space-y-2">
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
                      "type-body relative flex min-h-10 items-center gap-2 rounded-lg px-2 transition-[background-color,color] duration-ui ease-ui",
                      collapsed && "justify-center px-0",
                      active
                        ? "bg-[var(--accent-soft)] font-semibold text-[var(--text-primary)]"
                        : "font-medium text-[var(--text-secondary)] hover:bg-[var(--glass-1-fill-hover)] hover:text-[var(--text-primary)]"
                    )}
                  >
                    {active && (
                      <span
                        className="absolute bottom-2 left-0 top-2 w-1 rounded-full bg-[var(--accent)]"
                        aria-hidden="true"
                      />
                    )}
                    <IconBadge domain={item.domain} size="nav" active={active}>
                      <Icon size={16} aria-hidden="true" />
                    </IconBadge>
                    {!collapsed && (
                      <span className="flex min-w-0 flex-1 items-center justify-between gap-2">
                        <span className="truncate">{item.label}</span>
                        {item.id === "inbox" && inboxCount > 0 && (
                          <span className="type-caption rounded-full bg-[var(--accent)] px-2 py-1 text-white tabular-nums">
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
