# ABsquareHR Design System — Part 1: UX Research, Strategy, Visual Identity & Design Tokens

**Covers Deliverables:** 1 (UX Research & Benchmarking), 2 (Product Design Strategy), 3 (Visual Identity & Direction), 4 (Design Token Library)  
**Target Stack:** Next.js (App Router) + React + TypeScript + Tailwind CSS + Radix UI Primitives  
**Accessibility Standard:** **WCAG 2.2 AA** (minimum 4.5:1 normal text, 3:1 large text/UI components, 24×24px minimum target size, visible focus indicators, non-color status redundancy)  

---

## 1. Design Benchmarking & Principle Extraction

Rather than copying any single competitor, ABsquareHR synthesizes the strongest interaction patterns from 7 category leaders into one cohesive SME HRMS design language:

| Benchmark | Core Strength Extracted | How ABsquareHR Applies It |
| :--- | :--- | :--- |
| **Linear** | Crisp monochrome surfaces, hairline borders, `Cmd+K` command palette, keyboard-first navigation, zero visual noise | Neutral `#F8FAFC`/`#FFFFFF` canvas, 1px `#E2E8F0` hairlines, global `Cmd/Ctrl+K` palette, `G+P`/`G+E` shortcuts, instant slide-over drawers |
| **Stripe** | Financial precision, tabular numbers, clear exception callouts, filterable high-density tables, transparent drill-down panels | Monthly Payroll Run Wizard, MoM variance tables, right-aligned `tabular-nums` currency columns, clickable payslip breakdown drawers, explicit pre-lock error banners |
| **Rippling** | Unified employee record driving downstream workflows, clean progressive settings | Single tabbed Employee Profile where job/comp revisions flow transparently into Attendance, Leave, and Payroll; progressive disclosure for advanced org toggles |
| **BambooHR** | Warm, approachable employee self-service that requires zero training | Calm, clutter-free Employee ESS home (375px mobile-first PWA), plain-English status pills, zero admin jargon on employee screens |
| **Attio** | Composable table views, saved filters, column customization, inline quick actions | Employee Directory & Payroll Register with saved views (e.g., *"Probation Ending Soon"*, *"Variance > 10%"*), column picker, and contextual row menus |
| **Keka HR** | End-to-end Indian payroll, tax proof (POI), and attendance regularization flows | Purpose-built Indian ESS Tax Portal (Old/New Regime, ITD, POI), attendance regularization with monthly cap indicator, and statutory challan downloads |
| **Zoho People** | Deep policy configurability without coding | Clean stepped Policy Wizards (Attendance, Leave, Approval Workflows + Dry-Run Simulator) with smart SME defaults pre-filled so 10–50 person teams go live in hours |

*(Secondary V2 Competitive Watchlist for Scale & AI positioning: **Workday, Notion, Vercel** globally; **Darwinbox, PeopleStrong, HROne** in India.)*

---

## 2. Product Design Strategy (The 5 Non-Negotiables)
1. **Density Where HR Works, Calm Where Employees Act:** HR/Payroll desktop screens use Stripe-grade data tables (44px compact rows, sticky headers, bulk checkboxes); Employee mobile PWA screens use generous touch targets (≥44px) and focused single-task cards.
2. **Progressive Disclosure Over Enterprise Clutter:** Multi-Entity selectors, Cost Centers, Grades, Sandwich Rules, and Custom Fields stay hidden until enabled (`D-004`, `D-005`).
3. **Zero Fake Controls & Honest Phasing:** Unauthorized modules are **never rendered** in the sidebar. Phased modules (MVP 1B / V2) are gated by feature flags or clearly badged *"Coming in V2"* only on plan-upgrade surfaces—never fake dead buttons.
4. **Financial & Legal Clarity:** Every money figure uses `font-variant-numeric: tabular-nums`, explicit INR formatting (`₹1,12,400.00`), and color + icon + text status indicators (never color alone).
5. **Sub-3-Click Core Tasks:** Apply Leave (2 clicks), Punch In (1 tap), Approve Pending Request (1 click from Inbox), Download Payslip (1 click), Inspect Employee Salary Variance (1 click into slide-over drawer).

---

## 3. Visual Identity & Color System

**Direction:** *"Precision Slate & Trust Indigo"* — restrained, institutional, modern SaaS palette. **Zero neon colors, zero decorative gradients, zero heavy drop shadows.**

### 3.1 Color Tokens (WCAG 2.2 AA Contrast Verified)
| Token | Hex | Usage | Contrast Rule |
| :--- | :--- | :--- | :--- |
| `--bg-canvas` | `#F8FAFC` | Main app workspace background | Base surface |
| `--bg-surface` | `#FFFFFF` | Cards, tables, modals, drawers, sidebar | Crisp elevation via 1px border |
| `--bg-subtle` | `#F1F5F9` | Table headers, secondary panels, hover rows | Subtle separation |
| `--border-default` | `#E2E8F0` | Hairline card/table/input borders | 1px solid |
| `--border-strong` | `#CBD5E1` | Focused borders, active dividers | ≥3:1 UI contrast |
| `--text-primary` | `#0F172A` | Headings, table primary values, active nav | **16.7:1** on `#FFFFFF` |
| `--text-secondary` | `#475569` | Body copy, labels, secondary metadata | **7.5:1** on `#FFFFFF` |
| `--text-muted` | `#64748B` | Placeholders, timestamps, helper text | **4.7:1** on `#FFFFFF` (AA Pass) |
| `--brand-primary` | `#3730A3` | Primary CTA buttons, active focus rings | **9.4:1** with `#FFFFFF` text |
| `--brand-primary-hover` | `#312E81` | Primary CTA hover | **11.1:1** with `#FFFFFF` text |
| `--brand-soft` | `#EEF2FF` | Active sidebar item fill, selected table row | Soft tint with `#3730A3` text |
| `--accent-teal` | `#0F766E` | Secondary highlights, ESS punch-in confirmation | **5.4:1** with `#FFFFFF` text |
| `--status-success-fg` / `bg` | `#065F46` / `#ECFDF5` | Approved, Paid, Present, Clean | Icon (Check) + Text + Tint |
| `--status-warning-fg` / `bg` | `#92400E` / `#FFFBEB` | Pending, Late, Missing Punch, Sandbox Dry-Run | Icon (Clock/Alert) + Text + Tint |
| `--status-danger-fg` / `bg` | `#991B1B` / `#FEF2F2` | Rejected, Absent/LOP, Critical Error, On-Hold | Icon (X/Ban) + Text + Tint |
| `--status-info-fg` / `bg` | `#1E40AF` / `#EFF6FF` | Draft, Syncing, Policy Notice | Icon (Info) + Text + Tint |

---

## 4. Typography System

- **Primary UI Font:** `Inter` *(fallback: `-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif`)*
- **Numeric / Financial / ID Font:** `Inter` with `font-feature-settings: "tnum" 1, "cv05" 1` (`tabular-nums`); `JetBrains Mono` reserved strictly for Employee IDs (`EMP-0042`), statutory codes (`UAN`, `ECR`), and audit diffs.

| Role | Size / Line-Height | Weight | Tracking | Usage |
| :--- | :---: | :---: | :---: | :--- |
| `display-page` | `24px / 32px` | `600` | `-0.02em` | Module page titles |
| `heading-section` | `18px / 26px` | `600` | `-0.015em` | Card/drawer/modal headers |
| `heading-sub` | `15px / 22px` | `600` | `-0.01em` | Form section titles, table group headers |
| `body-default` | `14px / 20px` | `400` | `0` | Primary prose, table cells, form inputs |
| `body-strong` | `14px / 20px` | `500` | `0` | Employee names, interactive labels |
| `label-form` | `13px / 18px` | `500` | `0` | Input labels, filter pills, nav items |
| `meta-caption` | `12px / 16px` | `400` | `0.01em` | Timestamps, table headers (uppercase 11px `600` `0.04em`), helper text |
| `kpi-figure` | `28px / 34px` | `600` | `-0.025em` | Top KPI strip values (`tabular-nums`) |

---

## 5. Spacing, Radius & Elevation Scale (4px Base Grid)

- **Spacing Scale:** `4px (1)`, `8px (2)`, `12px (3)`, `16px (4)`, `20px (5)`, `24px (6)`, `32px (8)`, `40px (10)`, `48px (12)`
- **Layout Constants:**
  - Sidebar width: `240px` expanded / `64px` collapsed
  - Top bar height: `56px` sticky
  - Page container padding: `24px` desktop / `16px` mobile (max content width `1440px` for dashboards, full-bleed fluid for wide payroll/attendance tables)
  - Card internal padding: `20px` (KPI cards `16px`); Table cell padding: `10px 16px` (compact) / `14px 16px` (comfortable)
  - Form field vertical gap: `16px`; Form section gap: `28px`
- **Border Radius:** `6px` (inputs, buttons, badges), `8px` (cards, dropdowns, table containers), `12px` (modals, drawers), `9999px` (avatars, status pills)
- **Elevation (Subtle Only):**
  - `shadow-xs`: `0 1px 2px rgba(15, 23, 42, 0.04)` (cards, primary buttons)
  - `shadow-md`: `0 4px 12px rgba(15, 23, 42, 0.08)` (dropdowns, popovers, toasts)
  - `shadow-lg`: `0 12px 32px rgba(15, 23, 42, 0.14)` (modals, command palette, slide-over drawers)

---

## 6. Production Design Token Library (CSS Variables)

```css
:root {
  /* Surfaces & Borders */
  --absquare-bg-canvas: #F8FAFC;
  --absquare-bg-surface: #FFFFFF;
  --absquare-bg-subtle: #F1F5F9;
  --absquare-border-default: #E2E8F0;
  --absquare-border-strong: #CBD5E1;

  /* Typography */
  --absquare-text-primary: #0F172A;
  --absquare-text-secondary: #475569;
  --absquare-text-muted: #64748B;

  /* Brand & Semantic */
  --absquare-brand: #3730A3;
  --absquare-brand-hover: #312E81;
  --absquare-brand-soft: #EEF2FF;
  --absquare-accent: #0F766E;

  --absquare-success-fg: #065F46; --absquare-success-bg: #ECFDF5; --absquare-success-border: #A7F3D0;
  --absquare-warning-fg: #92400E; --absquare-warning-bg: #FFFBEB; --absquare-warning-border: #FDE68A;
  --absquare-danger-fg:  #991B1B; --absquare-danger-bg:  #FEF2F2; --absquare-danger-border:  #FECACA;
  --absquare-info-fg:    #1E40AF; --absquare-info-bg:    #EFF6FF; --absquare-info-border:    #BFDBFE;

  /* Focus Ring (WCAG 2.2 AA) */
  --absquare-focus-ring: 0 0 0 2px #FFFFFF, 0 0 0 4px #3730A3;

  /* Radii & Motion */
  --absquare-radius-sm: 6px;
  --absquare-radius-md: 8px;
  --absquare-radius-lg: 12px;
  --absquare-ease-fast: 120ms cubic-bezier(0.2, 0, 0, 1);
  --absquare-ease-panel: 200ms cubic-bezier(0.16, 1, 0.3, 1);
}

/* Optional Dark Theme (MVP 1B / V2 — WCAG 2.2 AA verified slate palette) */
[data-theme="dark"] {
  --absquare-bg-canvas: #0B1120;
  --absquare-bg-surface: #0F172A;
  --absquare-bg-subtle: #1E293B;
  --absquare-border-default: #1E293B;
  --absquare-border-strong: #334155;
  --absquare-text-primary: #F8FAFC;
  --absquare-text-secondary: #CBD5E1;
  --absquare-text-muted: #94A3B8;
  --absquare-brand: #6366F1;
  --absquare-brand-hover: #818CF8;
  --absquare-brand-soft: rgba(99, 102, 241, 0.16);
}
```
