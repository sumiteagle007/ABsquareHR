"use client";

import * as React from "react";
import { WarningCircle } from "@phosphor-icons/react";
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
          className="text-[13px] font-medium text-[var(--absquare-text-primary)]"
        >
          {label}
          {required && (
            <span className="ml-1 text-[var(--absquare-danger-fg)]" aria-hidden="true">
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
            "h-10 w-full rounded-[var(--absquare-radius-sm)] border bg-[var(--absquare-bg-surface)] px-3 text-[14px] text-[var(--absquare-text-primary)] placeholder:text-[var(--absquare-text-muted)] transition-colors",
            error
              ? "border-[var(--absquare-danger-fg)]"
              : "border-[var(--absquare-border-default)] hover:border-[var(--absquare-border-strong)]",
            "disabled:cursor-not-allowed disabled:bg-[var(--absquare-bg-subtle)] disabled:opacity-60",
            readOnly && "bg-[var(--absquare-bg-subtle)] text-[var(--absquare-text-secondary)]",
            className
          )}
          readOnly={readOnly}
          {...props}
        />
        {error ? (
          <p
            id={errorId}
            role="alert"
            className="flex items-center gap-1.5 text-[12px] text-[var(--absquare-danger-fg)]"
          >
            <WarningCircle size={14} className="shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </p>
        ) : helperText ? (
          <p id={helperId} className="text-[12px] text-[var(--absquare-text-muted)]">
            {helperText}
          </p>
        ) : null}
      </div>
    );
  }
);
Input.displayName = "Input";
