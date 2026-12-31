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
    "border border-transparent bg-[var(--accent)] text-[var(--on-accent)] hover:bg-[var(--accent-hover)]",
  secondary:
    "border border-[var(--glass-1-border)] bg-[var(--glass-1-fill)] text-[var(--text-primary)] hover:border-[var(--glass-1-border-hover)] hover:bg-[var(--glass-1-fill-hover)]",
  outline:
    "border border-[var(--glass-2-border)] bg-[var(--glass-2-fill)] text-[var(--text-primary)] hover:border-[var(--glass-2-border-hover)] hover:bg-[var(--glass-2-fill-hover)]",
  ghost:
    "border border-transparent bg-transparent text-[var(--text-secondary)] hover:bg-[var(--glass-1-fill-hover)] hover:text-[var(--text-primary)]",
  destructive:
    "border border-transparent bg-[#9f1d1d] text-white hover:bg-[#861818]",
};

const sizeClasses: Record<NonNullable<ButtonProps["size"]>, string> = {
  sm: "min-h-12 px-4 md:min-h-10",
  md: "min-h-12 px-4 md:min-h-10",
  lg: "min-h-12 px-6",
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
          "type-body inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-lg font-medium transition-[background-color,border-color,color,opacity] duration-ui ease-ui active:opacity-90 disabled:cursor-not-allowed disabled:opacity-50",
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
