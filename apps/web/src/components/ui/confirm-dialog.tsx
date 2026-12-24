"use client";

import * as React from "react";
import { Button } from "@/components/ui/button";

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = "Confirm",
  cancelLabel = "Cancel",
  tone = "danger",
  remarkLabel,
  remarkRequired = false,
  loading = false,
  onConfirm,
  onClose,
}: {
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  tone?: "danger" | "primary";
  remarkLabel?: string;
  remarkRequired?: boolean;
  loading?: boolean;
  onConfirm: (remark: string) => void;
  onClose: () => void;
}) {
  const [remark, setRemark] = React.useState("");

  React.useEffect(() => {
    if (open) setRemark("");
  }, [open]);

  React.useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;

  const blocked = remarkRequired && remark.trim().length === 0;

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-slate-900/40 p-4 sm:items-center"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-xl border border-[var(--absquare-border-default)] bg-[var(--absquare-bg-surface)] p-5 shadow-md"
        onClick={(event) => event.stopPropagation()}
      >
        <h2 id="confirm-dialog-title" className="text-[16px] font-semibold text-[var(--absquare-text-primary)]">
          {title}
        </h2>
        <p className="mt-2 text-[14px] text-[var(--absquare-text-secondary)]">{description}</p>
        {remarkLabel && (
          <label className="mt-4 block text-[13px] font-medium text-[var(--absquare-text-primary)]">
            {remarkLabel}
            <textarea
              value={remark}
              onChange={(event) => setRemark(event.target.value)}
              rows={3}
              className="mt-1.5 w-full rounded-lg border border-[var(--absquare-border-default)] bg-[var(--absquare-bg-surface)] px-3 py-2 text-[14px]"
            />
          </label>
        )}
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="outline" onClick={onClose}>
            {cancelLabel}
          </Button>
          <Button
            variant={tone === "danger" ? "destructive" : "primary"}
            loading={loading}
            disabled={blocked}
            onClick={() => onConfirm(remark.trim())}
          >
            {confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}
