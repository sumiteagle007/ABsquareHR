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
      <div className="flex flex-col gap-2">
        <label
          htmlFor={inputId}
          className="type-body font-medium text-[var(--text-primary)]"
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
            "type-body h-12 w-full rounded-lg border bg-[var(--glass-1-fill)] px-4 text-[var(--text-primary)] placeholder:text-[var(--text-muted)] transition-[background-color,border-color] duration-ui ease-ui md:h-10",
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
            className="type-caption flex items-center gap-1 text-[var(--danger-fg)]"
          >
            <WarningCircle size={16} className="shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </p>
        ) : helperText ? (
          <p id={helperId} className="type-caption text-[var(--text-muted)]">
            {helperText}
          </p>
        ) : null}
      </div>
    );
  }
);
Input.displayName = "Input";
