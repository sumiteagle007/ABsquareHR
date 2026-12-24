# ABsquareHR Design System — Part 2: 28-Component Library, Interaction & Accessibility Spec

**Covers Deliverables:** 5 (Complete Design System), 6 (Reusable Component Library), 14 (UI Component Documentation via Storybook), plus WCAG 2.2 AA Standards  
**Implementation Base:** Radix UI Primitives + Tailwind CSS + TanStack Table v8 + React Hook Form + Zod + Storybook  

---

## 1. Universal 8-State Matrix (Applied Across All 27 Components)

Every interactive component implements consistent, predictable states:
1. **Default:** Clean 1px border (`--absquare-border-default`), neutral surface.
2. **Hover:** Subtle surface shift (`--absquare-bg-subtle` or `--absquare-brand-hover`) in `120ms`.
3. **Active / Pressed:** `scale(0.99)` on buttons; `--absquare-brand-soft` + 2px left indicator on nav/tabs.
4. **Focus (Keyboard):** High-contrast double ring (`--absquare-focus-ring`: 2px white offset + 2px `#3730A3`) via `:focus-visible` (WCAG 2.2 Focus Appearance).
5. **Disabled:** `opacity: 0.5`, `cursor: not-allowed`, removed from tab order or `aria-disabled="true"` with tooltip explaining why (e.g., *"Payroll is Finalized — edits locked"*).
6. **Loading:** Inline 14px spinner + locked width (prevents layout shift) + disabled click (`Idempotency-Key` guard against duplicate submits).
7. **Error:** `1px solid #DC2626` border + inline `AlertCircle` icon + plain-English message linked via `aria-describedby`.
8. **Success:** Brief check icon + emerald border/toast confirmation (`aria-live="polite"`).

---

## 2. Complete 27-Component Library Specification

| # | Component | Variants & Core Anatomy | Key States & Behavior |
| :-: | :--- | :--- | :--- |
| 1 | **Button** | `Primary`, `Secondary`, `Outline`, `Ghost`, `Destructive`, `Icon-Only` (`sm 32px`, `md 36px`, `lg 44px mobile`) | Locks width during `Loading`; `Destructive` always triggers Confirmation Dialog on financial/delete actions. |
| 2 | **Input Field** | Text, Email, Password (show/hide), Currency (`₹` prefix, `tabular-nums`), Masked Sensitive (`PAN/Bank` with eye toggle) | Label always visible above input (never placeholder-only); red `*` + `aria-required`; preserves input on validation failure. |
| 3 | **Dropdown / Select** | Single-select Radix Popover with type-to-filter | Keyboard arrow nav; clear empty search state; supports grouping (e.g., Branches grouped by Legal Entity). |
| 4 | **Search Field** | Inline table search (300ms debounce) + Top-bar Global Search trigger (`Ctrl+K`) | Clear (`×`) button; live result count; ESC clears or closes. |
| 5 | **Date Picker** | Single date, Date Range (Leave / Report filters), Month-Year Picker (Payroll runs) | Quick presets (*This Month, Last Month, Current FY*); blocks invalid ranges (e.g., `end < start`); highlights Branch Holidays. |
| 6 | **Multi-Select** | Tokenized chip select with "Select All / Clear" (used for Branch/Dept/Role filters) | Truncates >3 chips into `+4 more` badge to keep filter bars single-line. |
| 7 | **Checkbox** | Standard + Indeterminate (table header bulk select) | `24×24px` clickable hit area (WCAG 2.2 Target Size). |
| 8 | **Radio Group** | Standard vertical list + Segmented Card Radio (e.g., *Old Regime vs. New Regime*, *Office vs. WFH*) | Full-card click target; arrow-key navigation. |
| 9 | **Toggle Switch** | Boolean settings (e.g., *Enable Multi-Entity*, *Sandwich Leave*, *PDF Password Protection*) | Immediate optimistic feedback or explicit Save bar for policy forms. |
| 10 | **Data Table** | TanStack Table v8: sticky header, sticky first/last columns, sort icons, **column resizing**, column visibility picker, row checkboxes, hover quick-actions | **Never turns into decorative cards on desktop.** Right-aligns all numbers/currency; supports saved filter views (Attio-style). **Inline editing strictly restricted to low-risk operational fields** (never financial, statutory, or effective-dated fields). |
| 11 | **Pagination** | Server-side cursor/page bar (`Showing 1–50 of 248`, rows-per-page `25/50/100`) | Preserves active filters & sort in URL query params (shareable/refresh-safe). |
| 12 | **Tabs** | Underline tabs (Employee Profile, Payroll Steps) + Pill sub-tabs (Approvals Inbox) | Shows count badges (`Pending (7)`); keyboard Left/Right switching; URL-synced. |
| 13 | **Status Badge** | Pill with **leading icon + text + semantic tint** (`Approved`, `Pending`, `Rejected`, `On-Hold`, `Dry-Run`, `Finalized`) | Never relies on color alone (WCAG 2.2). |
| 14 | **Tooltip** | Radix Tooltip (`250ms` delay, max `260px` width) | Used for truncated IDs, statutory formula explanations, and disabled button reasons. |
| 15 | **Modal** | Centered dialog (`sm 440px`, `md 600px`, `lg 800px`) with focus trap | Used for focused creation flows (Apply Leave, Add Ad-Hoc Input, Re-Auth on Session Expiry). |
| 16 | **Slide-Over Drawer** | Right-anchored panel (`480px` / `640px`) preserving background table scroll | Primary workhorse for Payslip Breakdown, Employee Quick View, Approval Inspection, and Receipt Preview. |
| 17 | **Confirmation Dialog** | High-friction modal for irreversible/sensitive ops (Payroll Stage-2 Finalize, Exit Termination, Role Delete) | Requires explicit typed confirmation or MFA OTP for Stage-1 Payroll Unlock & Bulk Delete. |
| 18 | **Toast Notification** | Bottom-right stack (max 3 visible), auto-dismiss `5s` (persistent on error) | Supports **Undo** button where safe (e.g., *"Employee archived — [Undo]"*). |
| 19 | **Breadcrumbs** | `Module / Sub-Section / Record Name` in top bar | Collapses middle segments on mobile. |
| 20 | **Navigation Menu** | Collapsible left sidebar (`240px` / `64px`) + mobile bottom tab bar (`5` primary items + `More` sheet) | Strictly role-filtered; nested sub-items expand smoothly; zero unauthorized items rendered. |
| 21 | **Charts** | Minimal Recharts/Visx (Bar, Stacked Bar, Line, Donut — max 4 series) | Only used where analytical value exists (Payroll Cost Trend, Attrition Rate, Daily Attendance Split). Includes accessible tabular data toggle. |
| 22 | **Empty States** | Crisp monochrome icon + 1-line explanation + primary CTA | Distinct states for *First-Time Empty* vs. *No Search Results* (`[Clear Filters]`). |
| 23 | **Loading Skeletons** | Exact-height shimmer blocks matching KPI cards, table rows, and profile tabs | Zero jarring layout shifts (CLS < 0.05). |
| 24 | **Error States** | Inline field errors, section retry banner, and 403/404/500 full-canvas states | Plain-English guidance + `Request ID` copy button for support. Never exposes stack traces or SQL errors. |
| 25 | **File Upload Control** | Drag-and-drop zone + camera capture on mobile PWA; client-side image compression (<300KB) for selfies | Shows progress bar, file type/size limits, malware `Scanning...` → `Verified` badge, and inline PDF/image preview. |
| 26 | **Employee Profile Card** | Compact avatar (initials fallback), Name, `EMP-ID`, Designation, Branch, Status pill, Manager link | Hover/click opens Quick-View Drawer with contextual actions (*View Profile, Adjust Leave, View Payslips*). |
| 27 | **Approval Timeline** | Vertical stepped ledger showing Requester → Step 1 (Manager) → Step 2 (Finance/HR) with timestamps, delegation badges, SLA timer & remarks | Highlights current pending approver clearly; preserves historical `workflow_version` snapshot. |
| 28 | **Activity Log** | Chronological audit feed (`Actor`, `Action`, `Before → After diff`, `Timestamp`, `Source / Support Grant / AI-Assisted badge`) | Read-only immutable view used on Employee 360°, Payroll Runs, and Audit Logs; filterable by actor & event type. |

---

## 3. Advanced Interaction Design & Keyboard Shortcuts

- **Global Command Palette (`Cmd/Ctrl + K`):** Inspired by Linear—instant RBAC-scoped search across Employees (jump straight to profile or quick-action *Apply Leave / View Attendance*), Navigation (`Go to Run Payroll`), and Quick Actions (`+ Add Employee`, `Import Excel`).
- **Keyboard Shortcuts (Desktop Power Users):**
  - `Cmd/Ctrl + K`: Open Command Palette
  - `G` then `D` / `E` / `A` / `L` / `P`: Jump to Dashboard / Employees / Attendance / Leave / Payroll
  - `J` / `K` + `Enter`: Navigate data table rows and open Slide-Over Drawer
  - `A` / `R` (inside Approvals Drawer): Focus Approve / Reject with reason
  - `[`: Toggle Sidebar Collapse
- **Forms UX Standard:**
  - Multi-section vertical forms with sticky bottom action bar (`Cancel` + `Save Draft` + `Submit`) for long flows (Employee Creation, Salary Structure, Tax Proofs).
  - Unsaved-changes guard modal if navigating away with dirty state.
  - Session-expiry modal re-authenticates inline without wiping unsaved form inputs.
- **Micro-Interactions:** Subtle `120ms` hover transitions, `200ms` drawer slide, skeleton loading, optimistic badge counters—respecting `prefers-reduced-motion: reduce`.

---

## 4. WCAG 2.2 AA Accessibility Checklist (Pre-Release Gate)
- [ ] All text ≥ 4.5:1 contrast (`#0F172A`, `#475569`, `#64748B` on `#FFFFFF`); UI borders/icons ≥ 3:1.
- [ ] 100% keyboard operable (Tab order, Focus Trap in modals/drawers, ESC dismissal, Skip-to-Main-Content link).
- [ ] Visible `:focus-visible` double-ring on every interactive control; never obscured by sticky headers (WCAG 2.2 Focus Not Obscured).
- [ ] Minimum `24×24px` interactive target size on desktop and `44×44px` on mobile touchscreens.
- [ ] Zero color-only status indicators (every badge pairs color + icon + text label).
- [ ] Screen-reader landmarks (`<nav>`, `<main>`, `<aside>`), `aria-live` regions for toasts/async payroll progress, and accessible chart data tables.
