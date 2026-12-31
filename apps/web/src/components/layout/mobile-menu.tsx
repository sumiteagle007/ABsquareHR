"use client";

import * as React from "react";
import Link from "next/link";
import { Key, SignOut } from "@phosphor-icons/react";
import type { AuthMe } from "@/lib/auth-context";
import { BrandLogo } from "@/components/brand/logo";
import { IconBadge } from "@/components/ui/icon-badge";
import { filterNavForUser } from "@/config/navigation";
import { formatLabel } from "@/lib/format-label";

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return parts.slice(0, 2).map((part) => part[0]?.toUpperCase() ?? "").join("") || "AB";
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
  React.useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const items = filterNavForUser(me);
  const role = me?.role_codes.find((code) => code !== "employee") ?? me?.role_codes[0];

  return (
    <div className="fixed inset-0 z-50 md:hidden">
      <button type="button" aria-label="Close menu" className="absolute inset-0 bg-black/40" onClick={onClose} />
      <aside className="glass-overlay absolute inset-y-0 left-0 flex w-[min(86vw,320px)] flex-col rounded-none pb-[calc(4.5rem+env(safe-area-inset-bottom))]">
        <div className="border-b border-[var(--glass-2-border)] px-4 py-4">
          <BrandLogo href="/dashboard" className="h-8" />
          <div className="mt-4 flex items-center gap-2">
            <span className="type-caption flex h-10 w-10 items-center justify-center rounded-full bg-[var(--accent-soft)] text-[var(--text-primary)]">
              {initials(me?.full_name ?? "")}
            </span>
            <div className="min-w-0">
              <p className="type-body truncate font-semibold">{me?.full_name}</p>
              {role && (
                <span className="type-caption mt-1 inline-flex rounded-full bg-[var(--surface-recessed)] px-2 py-1 text-[var(--text-secondary)]">
                  {formatLabel(role)}
                </span>
              )}
            </div>
          </div>
        </div>
        <nav aria-label="Menu" className="min-h-0 flex-1 overflow-y-auto overscroll-contain py-2">
          {items.map((item) => {
            const Icon = item.icon;
            return (
              <Link
                key={item.id}
                href={item.href}
                onClick={onClose}
                className="type-body flex min-h-12 items-center gap-2 px-4 text-[var(--text-primary)]"
              >
                <IconBadge domain={item.domain} size="nav">
                  <Icon size={16} aria-hidden="true" />
                </IconBadge>
                {item.label}
              </Link>
            );
          })}
        </nav>
        <Link
          href="/account/password"
          onClick={onClose}
          className="type-body flex min-h-12 items-center gap-2 border-t border-[var(--glass-2-border)] px-4 font-medium text-[var(--text-primary)]"
        >
          <Key size={20} aria-hidden="true" />
          Change password
        </Link>
        <button
          type="button"
          onClick={onLogout}
          className="type-body flex min-h-12 items-center gap-2 border-t border-[var(--glass-2-border)] px-4 font-medium text-[var(--danger-fg)]"
        >
          <SignOut size={20} aria-hidden="true" />
          Sign out
        </button>
      </aside>
    </div>
  );
}
