"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Search, X } from "lucide-react";
import { apiFetch } from "@/lib/api-client";
import { useAuth, type AuthMe } from "@/lib/auth-context";
import { filterNavForUser } from "@/components/layout/sidebar";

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
  const inputRef = React.useRef<HTMLInputElement>(null);

  React.useEffect(() => {
    if (open) {
      setQuery("");
      setTimeout(() => inputRef.current?.focus(), 10);
    }
  }, [open]);

  React.useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (open) onClose();
      } else if (e.key === "Escape" && open) {
        onClose();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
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

  if (!open) return null;

  const navItems = filterNavForUser(me).filter((item) =>
    item.label.toLowerCase().includes(trimmed.toLowerCase())
  );
  const liveHits = searchQ.data?.hits ?? [];

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Command palette"
      className="fixed inset-0 z-50 flex items-start justify-center bg-slate-900/40 px-4 pt-24"
      onClick={onClose}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className="w-full max-w-lg overflow-hidden rounded-[var(--karya-radius-lg)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] shadow-lg"
      >
        <div className="flex items-center gap-2.5 border-b border-[var(--karya-border-default)] px-4 py-3">
          <Search className="h-4 w-4 text-[var(--karya-text-muted)]" aria-hidden="true" />
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search employees, policies, reports, or modules..."
            className="w-full bg-transparent text-[14px] text-[var(--karya-text-primary)] placeholder:text-[var(--karya-text-muted)] focus:outline-none"
          />
          <button
            type="button"
            onClick={onClose}
            aria-label="Close command palette"
            className="rounded p-1 text-[var(--karya-text-muted)] hover:bg-[var(--karya-bg-subtle)]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="max-h-80 overflow-y-auto p-2">
          {liveHits.length > 0 && (
            <div className="mb-2">
              <div className="px-3 py-1 text-[11px] font-semibold uppercase tracking-wide text-[var(--karya-text-muted)]">
                Workspace Results
              </div>
              <ul>
                {liveHits.map((hit) => (
                  <li key={`${hit.kind}-${hit.id}`}>
                    <button
                      type="button"
                      onClick={() => {
                        onClose();
                        router.push(hit.href);
                      }}
                      className="flex w-full items-center justify-between rounded-[var(--karya-radius-sm)] px-3 py-2 text-left text-[13px] hover:bg-[var(--karya-bg-subtle)]"
                    >
                      <div>
                        <div className="font-medium text-[var(--karya-text-primary)]">
                          {hit.title}
                        </div>
                        <div className="text-[11px] text-[var(--karya-text-muted)]">
                          {hit.subtitle}
                        </div>
                      </div>
                      <span className="rounded bg-[var(--karya-bg-subtle)] px-1.5 py-0.5 text-[10px] uppercase text-[var(--karya-text-secondary)]">
                        {hit.kind}
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          <div className="px-3 py-1 text-[11px] font-semibold uppercase tracking-wide text-[var(--karya-text-muted)]">
            Navigation
          </div>
          <ul>
            {navItems.length === 0 && liveHits.length === 0 ? (
              <li className="px-3 py-6 text-center text-[13px] text-[var(--karya-text-muted)]">
                No authorized destinations match &ldquo;{query}&rdquo;.
              </li>
            ) : (
              navItems.map((item) => {
                const Icon = item.icon;
                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      onClick={() => {
                        onClose();
                        router.push(item.href);
                      }}
                      className="flex w-full items-center justify-between rounded-[var(--karya-radius-sm)] px-3 py-2 text-left text-[13px] text-[var(--karya-text-primary)] hover:bg-[var(--karya-bg-subtle)]"
                    >
                      <span className="flex items-center gap-2.5">
                        <Icon className="h-4 w-4 text-[var(--karya-text-secondary)]" />
                        <span>{item.label}</span>
                      </span>
                      <span className="text-[11px] text-[var(--karya-text-muted)]">
                        {item.availableInSprint1 ? "Active" : "Next"}
                      </span>
                    </button>
                  </li>
                );
              })
            )}
          </ul>
        </div>
      </div>
    </div>
  );
}
