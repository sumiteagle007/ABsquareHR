"use client";

import * as React from "react";
import { AlertCircle } from "lucide-react";
import { cn } from "@/lib/utils";

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label: string;
  error?: string;
  helperText?: string;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ id, label, error, helperText, required, className, readOnly, ...props }, ref) => {
    const generatedId = React.useId();
    const inputId = id ?? generatedId;
    const errorId = `${inputId}-error`;
    const helperId = `${inputId}-helper`;

    return (
      <div className="flex flex-col gap-1.5">
        <label
          htmlFor={inputId}
          className="text-[13px] font-medium text-[var(--karya-text-primary)]"
        >
          {label}
          {required && (
            <span className="ml-1 text-[var(--karya-danger-fg)]" aria-hidden="true">
              *
            </span>
          )}
        </label>
        <input
          ref={ref}
          id={inputId}
          required={required}
          aria-required={required || undefined}
          aria-invalid={error ? "true" : undefined}
          aria-describedby={error ? errorId : helperText ? helperId : undefined}
          className={cn(
            "h-10 w-full rounded-[var(--karya-radius-sm)] border bg-[var(--karya-bg-surface)] px-3 text-[14px] text-[var(--karya-text-primary)] placeholder:text-[var(--karya-text-muted)] transition-colors",
            error
              ? "border-[var(--karya-danger-fg)]"
              : "border-[var(--karya-border-default)] hover:border-[var(--karya-border-strong)]",
            "disabled:cursor-not-allowed disabled:bg-[var(--karya-bg-subtle)] disabled:opacity-60",
            readOnly && "bg-[var(--karya-bg-subtle)] text-[var(--karya-text-secondary)]",
            className
          )}
          readOnly={readOnly}
          {...props}
        />
        {error ? (
          <p
            id={errorId}
            role="alert"
            className="flex items-center gap-1.5 text-[12px] text-[var(--karya-danger-fg)]"
          >
            <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </p>
        ) : helperText ? (
          <p id={helperId} className="text-[12px] text-[var(--karya-text-muted)]">
            {helperText}
          </p>
        ) : null}
      </div>
    );
  }
);
Input.displayName = "Input";
