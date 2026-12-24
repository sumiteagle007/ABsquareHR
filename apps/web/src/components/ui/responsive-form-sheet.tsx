"use client";

import * as React from "react";
import { Drawer } from "@/components/ui/drawer";
import { Button } from "@/components/ui/button";

export function ResponsiveFormSheet({
  open,
  onClose,
  title,
  description,
  children,
  submitLabel = "Save",
  cancelLabel = "Cancel",
  loading = false,
  submitDisabled = false,
  onSubmit,
  width = "md",
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  description?: string;
  children: React.ReactNode;
  submitLabel?: string;
  cancelLabel?: string;
  loading?: boolean;
  submitDisabled?: boolean;
  onSubmit: () => void;
  width?: "md" | "lg";
}) {
  return (
    <Drawer open={open} onClose={onClose} title={title} description={description} width={width}>
      <form
        className="flex min-h-full flex-col"
        onSubmit={(event) => {
          event.preventDefault();
          onSubmit();
        }}
      >
        <div className="flex-1 space-y-4 pb-24">{children}</div>
        <div className="sticky bottom-0 -mx-5 mt-auto flex justify-end gap-2 border-t border-[var(--absquare-border-default)] bg-[var(--absquare-bg-surface)] px-5 py-3">
          <Button type="button" variant="outline" onClick={onClose}>
            {cancelLabel}
          </Button>
          <Button type="submit" loading={loading} disabled={submitDisabled}>
            {submitLabel}
          </Button>
        </div>
      </form>
    </Drawer>
  );
}
