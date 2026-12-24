"use client";

import * as React from "react";
import { CircleNotch } from "@phosphor-icons/react";
import { cn } from "@/lib/utils";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "outline" | "ghost" | "destructive";
  size?: "sm" | "md" | "lg";
  loading?: boolean;
}

const variantClasses: Record<NonNullable<ButtonProps["variant"]>, string> = {
  primary:
    "bg-[var(--absquare-brand)] text-white hover:bg-[var(--absquare-brand-hover)] shadow-xs border border-transparent",
  secondary:
    "bg-[var(--absquare-bg-subtle)] text-[var(--absquare-text-primary)] hover:bg-[var(--absquare-border-default)] border border-[var(--absquare-border-default)]",
  outline:
    "bg-[var(--absquare-bg-surface)] text-[var(--absquare-text-primary)] hover:bg-[var(--absquare-bg-subtle)] border border-[var(--absquare-border-strong)] shadow-xs",
  ghost:
    "bg-transparent text-[var(--absquare-text-secondary)] hover:bg-[var(--absquare-bg-subtle)] hover:text-[var(--absquare-text-primary)] border border-transparent",
  destructive:
    "bg-[var(--absquare-danger-fg)] text-white hover:opacity-90 shadow-xs border border-transparent",
};

const sizeClasses: Record<NonNullable<ButtonProps["size"]>, string> = {
  sm: "min-h-8 px-3 text-[13px]",
  md: "min-h-9 px-4 text-[14px]",
  lg: "min-h-11 px-5 text-[14px]",
};

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      className,
      variant = "primary",
      size = "md",
      loading = false,
      disabled,
      children,
      type = "button",
      ...props
    },
    ref
  ) => {
    const isDisabled = Boolean(disabled || loading);
    return (
      <button
        ref={ref}
        type={type}
        disabled={isDisabled}
        aria-busy={loading || undefined}
        className={cn(
          "inline-flex min-h-11 shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-lg font-medium transition-all duration-100 active:scale-[0.99] disabled:cursor-not-allowed disabled:opacity-50 md:min-h-0",
          variantClasses[variant],
          sizeClasses[size],
          className
        )}
        {...props}
      >
        {loading && <CircleNotch size={16} className="shrink-0 animate-spin" aria-hidden="true" />}
        {children}
      </button>
    );
  }
);
Button.displayName = "Button";
