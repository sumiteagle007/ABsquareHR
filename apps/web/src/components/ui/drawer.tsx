"use client";

import * as React from "react";
import { X } from "lucide-react";
import { cn } from "@/lib/utils";

export function Drawer({
  open,
  onClose,
  title,
  description,
  width = "md",
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  width?: "md" | "lg";
  children: React.ReactNode;
}) {
  React.useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/40"
      onClick={onClose}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        className={cn(
          "flex h-[100dvh] w-full flex-col border-l border-[var(--absquare-border-default)] bg-[var(--absquare-bg-surface)] shadow-lg sm:h-full",
          width === "lg" ? "sm:max-w-2xl" : "sm:max-w-lg"
        )}
      >
        <div className="flex items-start justify-between border-b border-[var(--absquare-border-default)] px-5 py-4">
          <div>
            <h2 className="text-[18px] font-semibold text-[var(--absquare-text-primary)]">{title}</h2>
            {description && (
              <p className="mt-0.5 text-[13px] text-[var(--absquare-text-secondary)]">
                {description}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close drawer"
            className="inline-flex h-11 w-11 items-center justify-center rounded-lg text-[var(--absquare-text-muted)] hover:bg-[var(--absquare-bg-subtle)] sm:h-9 sm:w-9"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-5">{children}</div>
      </div>
    </div>
  );
}
