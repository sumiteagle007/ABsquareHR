import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["var(--font-inter)", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      fontSize: {
        display: ["32px", { lineHeight: "40px", letterSpacing: "-0.02em", fontWeight: "600" }],
        heading: ["20px", { lineHeight: "28px", letterSpacing: "-0.01em", fontWeight: "600" }],
        body: ["16px", { lineHeight: "24px", letterSpacing: "0", fontWeight: "400" }],
        caption: ["12px", { lineHeight: "16px", letterSpacing: "0.02em", fontWeight: "500" }],
      },
      colors: {
        canvas: "var(--canvas)",
        surface: "var(--glass-1-fill)",
        subtle: "var(--surface-recessed)",
        border: {
          DEFAULT: "var(--glass-1-border)",
          strong: "var(--glass-1-border-hover)",
        },
        text: {
          primary: "var(--text-primary)",
          secondary: "var(--text-secondary)",
          muted: "var(--text-muted)",
        },
        brand: {
          DEFAULT: "var(--accent)",
          hover: "var(--accent-hover)",
          soft: "var(--accent-soft)",
        },
        accent: "var(--accent)",
      },
      boxShadow: {
        xs: "var(--glass-specular)",
        md: "var(--glass-specular), var(--glass-2-shadow)",
        lg: "var(--glass-specular), var(--glass-2-shadow)",
      },
      transitionTimingFunction: {
        ui: "cubic-bezier(0.2, 0.8, 0.2, 1)",
      },
      transitionDuration: {
        ui: "180ms",
      },
    },
  },
  plugins: [],
};

export default config;
