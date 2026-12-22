"use client";

import * as React from "react";
import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from "lucide-react";
import { generateId } from "@/lib/utils";

export type ToastTone = "success" | "error" | "danger" | "warning" | "info";

export interface ToastItem {
  id: string;
  tone: ToastTone;
  title: string;
  description?: string;
}

interface ToastContextValue {
  pushToast: (toast: Omit<ToastItem, "id">) => void;
}

const ToastContext = React.createContext<ToastContextValue | null>(null);

type GlobalToastListener = (toast: Omit<ToastItem, "id">) => void;
let globalToastListener: GlobalToastListener | null = null;

export function emitGlobalToast(toast: Omit<ToastItem, "id">): void {
  globalToastListener?.(toast);
}

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = React.useState<ToastItem[]>([]);

  const pushToast = React.useCallback((toast: Omit<ToastItem, "id">) => {
    const id = generateId();
    setToasts((prev) => [...prev.slice(-2), { ...toast, id }]);
    const ttlMs =
      toast.tone === "error" || toast.tone === "danger" ? 8000 : 5000;
    setTimeout(() => {
      setToasts((prev) => prev.filter((item) => item.id !== id));
    }, ttlMs);
  }, []);

  React.useEffect(() => {
    globalToastListener = pushToast;
    return () => {
      if (globalToastListener === pushToast) {
        globalToastListener = null;
      }
    };
  }, [pushToast]);

  return (
    <ToastContext.Provider value={{ pushToast }}>
      {children}
      <div
        aria-live="polite"
        className="fixed bottom-4 right-4 z-50 flex w-full max-w-sm flex-col gap-2 px-4 sm:px-0"
      >
        {toasts.map((toast) => (
          <div
            key={toast.id}
            role="status"
            className="flex items-start gap-3 rounded-[var(--karya-radius-md)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] p-3.5 shadow-md"
          >
            {toast.tone === "success" ? (
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--karya-success-fg)]" />
            ) : toast.tone === "warning" ? (
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--karya-warning-fg)]" />
            ) : toast.tone === "info" ? (
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--karya-info-fg)]" />
            ) : (
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--karya-danger-fg)]" />
            )}
            <div className="flex-1 text-[13px]">
              <p className="font-medium text-[var(--karya-text-primary)]">{toast.title}</p>
              {toast.description && (
                <p className="mt-0.5 text-[12px] text-[var(--karya-text-secondary)]">
                  {toast.description}
                </p>
              )}
            </div>
            <button
              type="button"
              aria-label="Dismiss notification"
              onClick={() => setToasts((prev) => prev.filter((item) => item.id !== toast.id))}
              className="rounded p-1 text-[var(--karya-text-muted)] hover:bg-[var(--karya-bg-subtle)]"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const ctx = React.useContext(ToastContext);
  if (!ctx) {
    throw new Error("useToast must be used within ToastProvider");
  }
  return ctx;
}
