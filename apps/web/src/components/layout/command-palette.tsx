"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Command } from "cmdk";
import { apiFetch } from "@/lib/api-client";
import { useAuth, type AuthMe } from "@/lib/auth-context";
import { filterNavForUser, hasTeamLeadAccess, pathRequiresTeamLead } from "@/config/navigation";

interface GlobalSearchHit {
  kind: "employee" | "policy" | "announcement" | "report";
  id: string;
  title: string;
  subtitle: string;
  href: string;
}

interface GlobalSearchResponse {
  query: string;
  hits: GlobalSearchHit[];
}

export function CommandPalette({
  open,
  onClose,
  me,
}: {
  open: boolean;
  onClose: () => void;
  me: AuthMe | null;
}) {
  const router = useRouter();
  const { token } = useAuth();
  const [query, setQuery] = React.useState("");

  React.useEffect(() => {
    if (open) setQuery("");
  }, [open]);

  React.useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const trimmed = query.trim();
  const searchQ = useQuery({
    queryKey: ["global-search", me?.tenant_id, trimmed],
    enabled: Boolean(open && token && trimmed.length >= 2),
    queryFn: () =>
      apiFetch<GlobalSearchResponse>(`/reports/search?q=${encodeURIComponent(trimmed)}`, {
        token,
      }),
  });

  const permissions = new Set(me?.permissions ?? []);
  const actions = [
    { id: "punch", label: "Punch In", href: "/attendance", show: permissions.has("attendance.view") },
    { id: "break", label: "Start Break", href: "/breaks", show: permissions.has("attendance.view") },
    { id: "leave", label: "Apply Leave", href: "/leave", show: permissions.has("leave.view") },
  ].filter((action) => action.show);

  const go = (href: string) => {
    onClose();
    router.push(href);
  };

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-[var(--scrim)] px-4 pt-24"
      onClick={onClose}
    >
      <Command
        label="Command palette"
        className="glass-overlay w-full max-w-lg overflow-hidden rounded-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <Command.Input
          autoFocus
          value={query}
          onValueChange={setQuery}
          placeholder="Search pages, employees, actions..."
          className="type-body h-12 w-full border-b border-[var(--glass-2-border)] bg-transparent px-4 outline-none"
        />
        <Command.List className="max-h-80 overflow-y-auto p-2">
          <Command.Empty className="type-body px-4 py-6 text-center text-[var(--text-muted)]">
            No authorized destinations match “{query}”.
          </Command.Empty>
          <Command.Group heading="Actions">
            {actions.map((action) => (
              <Command.Item
                key={action.id}
                value={action.label}
                onSelect={() => go(action.href)}
                className="type-body min-h-12 cursor-pointer rounded-lg px-4 py-2 aria-selected:bg-[var(--glass-1-fill-hover)] md:min-h-10"
              >
                {action.label}
              </Command.Item>
            ))}
          </Command.Group>
          {(searchQ.data?.hits ?? []).length > 0 && (
            <Command.Group heading="Workspace">
              {(searchQ.data?.hits ?? [])
                .filter((hit) => hasTeamLeadAccess(me) || !pathRequiresTeamLead(hit.href.split("?")[0]))
                .map((hit) => (
                <Command.Item
                  key={`${hit.kind}-${hit.id}`}
                  value={`${hit.title} ${hit.subtitle}`}
                  onSelect={() => go(hit.href)}
                  className="type-body min-h-12 cursor-pointer rounded-lg px-4 py-2 aria-selected:bg-[var(--glass-1-fill-hover)] md:min-h-10"
                >
                  <div className="font-medium">{hit.title}</div>
                  <div className="type-caption text-[var(--text-muted)]">{hit.subtitle}</div>
                </Command.Item>
              ))}
            </Command.Group>
          )}
          <Command.Group heading="Pages">
            {filterNavForUser(me).map((item) => (
              <Command.Item
                key={item.id}
                value={item.label}
                onSelect={() => go(item.href)}
                className="type-body min-h-12 cursor-pointer rounded-lg px-4 py-2 aria-selected:bg-[var(--glass-1-fill-hover)] md:min-h-10"
              >
                {item.label}
              </Command.Item>
            ))}
          </Command.Group>
        </Command.List>
      </Command>
    </div>
  );
}
