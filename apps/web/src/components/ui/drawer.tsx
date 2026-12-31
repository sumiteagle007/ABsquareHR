"use client";

import * as React from "react";
import { X } from "@phosphor-icons/react";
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
  const panelRef = React.useRef<HTMLDivElement>(null);
  const onCloseRef = React.useRef(onClose);
  onCloseRef.current = onClose;

  React.useEffect(() => {
    if (!open) return;
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCloseRef.current();
    };
    window.addEventListener("keydown", onKey);
    panelRef.current?.focus();
    return () => {
      document.body.style.overflow = previous;
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label={title}
      className="fixed inset-0 z-50 flex items-end justify-center bg-[var(--scrim)] md:items-stretch md:justify-end"
      onClick={onClose}
    >
      <div
        ref={panelRef}
        tabIndex={-1}
        onClick={(e) => e.stopPropagation()}
        className={cn(
          "glass-overlay flex max-h-[92dvh] w-full flex-col rounded-t-2xl outline-none md:h-full md:max-h-none md:rounded-none md:border-y-0 md:border-r-0",
          width === "lg" ? "md:max-w-2xl" : "md:max-w-lg"
        )}
      >
        <div className="mx-auto mt-2 h-1 w-10 rounded-full bg-[var(--glass-2-border)] md:hidden" aria-hidden="true" />
        <div className="flex items-start justify-between gap-4 border-b border-[var(--glass-2-border)] px-4 py-4 md:px-6">
          <div>
            <h2 className="type-heading text-[var(--text-primary)]">{title}</h2>
            {description && (
              <p className="type-body mt-2 text-[var(--text-secondary)]">{description}</p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close drawer"
            className="inline-flex h-12 w-12 items-center justify-center rounded-lg text-[var(--text-muted)] transition-[background-color,color] duration-ui ease-ui hover:bg-[var(--glass-1-fill-hover)] hover:text-[var(--text-primary)] md:h-10 md:w-10"
          >
            <X size={20} />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-4 pb-[calc(1.5rem+env(safe-area-inset-bottom))] md:p-6">{children}</div>
      </div>
    </div>
  );
}
