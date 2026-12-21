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
        canvas: "var(--karya-bg-canvas)",
        surface: "var(--karya-bg-surface)",
        subtle: "var(--karya-bg-subtle)",
        border: {
          DEFAULT: "var(--karya-border-default)",
          strong: "var(--karya-border-strong)",
        },
        text: {
          primary: "var(--karya-text-primary)",
          secondary: "var(--karya-text-secondary)",
          muted: "var(--karya-text-muted)",
        },
        brand: {
          DEFAULT: "var(--karya-brand)",
          hover: "var(--karya-brand-hover)",
          soft: "var(--karya-brand-soft)",
        },
        accent: "var(--karya-accent)",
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
