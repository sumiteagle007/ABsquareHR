import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-inter)", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      colors: {
        canvas: "var(--absquare-bg-canvas)",
        surface: "var(--absquare-bg-surface)",
        subtle: "var(--absquare-bg-subtle)",
        border: {
          DEFAULT: "var(--absquare-border-default)",
          strong: "var(--absquare-border-strong)",
        },
        text: {
          primary: "var(--absquare-text-primary)",
          secondary: "var(--absquare-text-secondary)",
          muted: "var(--absquare-text-muted)",
        },
        brand: {
          DEFAULT: "var(--absquare-brand)",
          hover: "var(--absquare-brand-hover)",
          soft: "var(--absquare-brand-soft)",
        },
        accent: "var(--absquare-accent)",
      },
      boxShadow: {
        xs: "0 1px 2px rgba(15, 23, 42, 0.04)",
        md: "0 4px 12px rgba(15, 23, 42, 0.08)",
        lg: "0 12px 32px rgba(15, 23, 42, 0.14)",
      },
    },
  },
  plugins: [],
};

export default config;
