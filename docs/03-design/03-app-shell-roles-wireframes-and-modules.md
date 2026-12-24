# ABsquareHR Design System — Part 3: Application Shell, 5 Role Experiences & 10 Module Blueprints

**Covers Deliverables:** 7 (Navigation Architecture), 8 (Role-Based Dashboards), 9 (Module-Wise Screen Designs), 10 (Desktop 1440px Specs), 11 (Mobile 375px Specs)  
**Phasing Integrity:** Every screen respects our locked **MVP 1A / MVP 1B / Version 2** boundaries (`D-022`) and **RBAC Matrix** (`04_User_Roles_and_Permission_Matrix.md`). Unauthorized modules are never rendered.

---

## 1. Application Navigation Architecture

### Desktop Shell (1440px / 1280px)
- **Left Collapsible Sidebar (`240px` / `64px`):**
  - Top: Company Logo + **Workspace / Legal Entity Switcher** *(only visible if user belongs to >1 tenant or `multi_entity_enabled = true`)*.
  - Core Nav Groups (strictly role-filtered, max 8–10 clean top-level items in MVP 1A to avoid enterprise clutter):
    - *Overview:* Dashboard, **Unified Task Inbox** *(Approvals + Probation, Doc Verification & Payroll Exceptions — live badge)*
    - *People:* Organization, Employees *(includes Assets & Disciplinary tabs in 1B)*, Onboarding *(1B)*, Recruitment *(V2)*
    - *Time:* Attendance, Leave
    - *Money:* Payroll, Expenses *(1B)*
    - *Growth & Exit:* Performance *(V2)*, Exit Management *(1A HR / 1B Full)*
    - *Governance:* Documents & Policies, Reports, Settings *(Roles, Workflows + Dry-Run Simulator (1B), Billing, Audit Logs)*
    - *Intelligence (V2 Scale Plan Only):* **AI Assistant** *(top-bar & sidebar entry point only when enabled on Scale plan)*
- **Top Utility Bar (`56px` sticky):** Breadcrumbs (left) • Global Command Search `Ctrl+K` (center) • Quick Add `+`, Notifications Bell, Help/Support, Role-View Toggle (*Admin View ↔ My ESS*), User Avatar (right).

### Mobile PWA Shell (375px – 430px)
- **Bottom Tab Bar (54px + safe-area):** `Home` • `Punch` • `Leave` • `Payslips` • `More` (opens drawer with Expenses *(1B)*, Approvals *(if manager)*, Profile, Policies, HR Queries).
- **Zero Horizontal Overflow:** All tables switch to structured compact mobile list rows with tap-to-open detail sheets; forms stack single-column with `44px` touch targets.

---

## 2. Five Role-Based User Experiences

| Role | Default Landing & Mental Model | Primary Focus & Strictly Hidden Items |
| :--- | :--- | :--- |
| **1. Platform Super Admin** | **Platform Control Console** | Tenants table, Subscription/MRR status, Usage & Seat metering, Statutory Rule Pack publisher (Draft → CA Validated → Published), Active Support Access Sessions (`READ ONLY` / `EDIT` timer banner), System Health. **Zero access to tenant employee/payroll data without active grant (`D-007`).** |
| **2. Company Owner & Company Admin** *(Separated per `BUG-008`)* | **Executive / Admin Overview** | **Owner:** Headcount, Monthly Payroll Cost & MoM Delta, Attrition %, Billing/Seats, Support Access, Audit Logs, Stage-1 Payroll Unlock. **Admin:** Day-1 Setup Checklist, Org Structure, Policies, Non-Payroll Roles, Billing. *Admin never sees Payroll/CTC unless explicitly granted by Owner.* |
| **3. HR Manager (Head / Exec)** | **Operations Command Center** | Today's Attendance Split, Late/Missing Punch Exceptions, Pending Leave & Exit Actions, Probation & Document Expiry Alerts (Next 30d), Open HR Queries, Onboarding Pipeline *(1B)*. *HR Executive sees branch-scoped data only, zero CTC.* |
| **4. Reporting Manager / TL** | **My Team Hub** | Unified **Approvals Inbox** (1-click drawer for Leave, Regularization, OT, Expenses *(1B)*), "Who's Out Today" strip, Team Attendance Exceptions, Team Leave Calendar, Upcoming Team Probations. *Zero access to team salaries, bank details, or payroll.* |
| **5. Employee (ESS / Mobile PWA)** | **Personal Self-Service Home** | Giant Clock-In/Out Card (Office / WFH / Field + GPS/Selfie + Offline Sync banner), Leave Balance Strip, Latest Payslip (`Show/Hide` Net Pay + 1-click PDF), My Requests Timeline, Upcoming Holidays & Announcements. *Zero administrative chrome.* |

---

## 3. Module-Wise UI/UX Blueprint (All 10 Modules)

### A. Dashboards & Unified Task Inbox (`MVP 1A`)
- **Rule:** Maximum 4 top KPI cards, zero decorative vanity charts. Every KPI card is clickable and filters directly into the underlying table.
- **Unified Task & Action Inbox (`MVP 1A`):** Upgrades the Approvals Inbox into a single action center surfacing **Leave Approvals, Attendance Regularizations, Overtime, Expense Approvals *(1B)*, Onboarding Tasks *(1B)*, Document Verifications, Payroll Exceptions, Probation Confirmations, Exit Approvals *(1B)*, and Policy Acknowledgments**—with **Priority badges, Due Dates, Aging counters (`3d overdue`), Escalation indicators, bulk approve (where safe), and 1-click jump to record**.
- **HR Dashboard Layout:** 4-KPI strip (*Active Headcount, Present Today %, On Leave Today, Pending Tasks*) → 2-column action grid (*Left: Attendance & Regularization Exceptions Table; Right: Probation, Contract & Doc Expiry Alerts + Open HR Queries*) → Bottom (*6-Month Headcount & Attrition Trend — toggleable to table*).
- **Employee Dashboard:** Mobile-first 2-column desktop / single-column 375px stack: Punch Card + Leave Balances + Latest Payslip + My Requests + Announcements.

### B. Employee 360° Management (`MVP 1A` / `1B`)
- **Directory View:** Attio-inspired high-density table (`Employee`, `ID`, `Branch`, `Department`, `Designation`, `Manager`, `Status`, `DOJ`) with saved filter views (*All Active, On Probation, Notice Period, Missing KYC*), column customizer + resizing, Bulk Excel Import CTA, and row hover quick-actions.
- **Employee 360° Profile (Clean Tabbed Layout):** Sticky header (Avatar, Name, `EMP-ID`, Status badge, Quick Actions `...`: *Transfer, Promote, Revise Salary, Initiate Exit*) + Tabs:
  1. `Overview & Job` (Org details, reporting line, `pay_group_id`)
  2. `Personal & Nominees` (Emergency contacts, dependents, DPDP consent log)
  3. `Compensation` *(RBAC-gated: current CTC breakdown + effective-dated revision timeline)*
  4. `Documents` *(KMS Vault: `kyc`, `tax_proofs`, and `training_certifications` tags, malware scan status, expiry badges)*
  5. `Job, Appraisal & Activity History` (Immutable timeline + Activity Log #28)
  6. `Assets` *(1B)*
  7. `Disciplinary & Compliance` *(1B — strictly restricted to HR Head & Company Owner)*

### C. Attendance Management (`MVP 1A` / Rotational Rosters `1B`)
- **Sub-Navigation Tabs:** `Daily Register` • `Monthly Matrix` • `Exceptions & Regularizations` • `Overtime` • `Shift Rosters (1B)` • `Cutoff Lock`.
- **Daily Register:** Dense table with instant filter chips (*Missing Punch, Late, Offline-Drift Flagged, WFH, Absent*), clickable selfie/GPS verification popover, and bulk HR actions (*Bulk Regularize, Export Excel*).
- **Monthly Matrix:** Sticky employee column × Days 1–31 color+letter cells (`P`, `HD`, `L`, `WO`, `H`, `A`, `MP`) with one-click Payroll Cutoff Lock per Pay Group.

### D. Leave Management (`MVP 1A`)
- **Sub-Navigation Tabs:** `My Leave / Apply` • `Team Calendar` • `Approvals Inbox` • `Balances & Ledger` • `Policies`.
- **Apply Leave Modal:** Live policy calculator showing exact breakdown *before* submit (*Requested: 3 days • Sandwich: +1 day • Net Chargeable: 4.0 EL • Remaining: 7.0 EL*) + automatic Medical Certificate upload prompt when triggered.
- **Balances & Ledger Drawer:** Clicking any balance opens the immutable **`leave_ledger`** timeline (every accrual, usage, cancellation, and HR adjustment with timestamp & actor) so employees never question their balance.

### E. Payroll Management (`MVP 1A` / Form 24Q & 16 `1B`)
- **Stripe-Grade Financial Layout:**
  - **Payroll Home:** Active Pay Group cards (`Salaried — Cutoff 31st`, `Contract — Cutoff 25th`), Step Progress Bar, Statutory Due-Date strip, and `Sandbox Dry-Run` toggle (bright amber watermark banner when active).
  - **4-Step Payroll Run Wizard:**
    1. `Inputs & Cutoffs`: Attendance Lock status, Mid-Year YTD Opening Balances sign-off, One-Time Ad-Hoc Inputs upload, Loans/Advances, Approved Expenses *(1B)*, F&F queue.
    2. `Pre-Payroll Validation`: Dedicated exception banner grouping **Blockers** (Negative Net Pay, Missing Bank IFSC) vs. **Warnings** (Missing UAN, High Variance >15%).
    3. `Review & Variance Table`: High-density financial table (`tabular-nums`, right-aligned) with `Variance vs. Last Month` column, `Hold Salary` toggle per row, and click-to-open **Payslip Breakdown Drawer** (Earnings, Deductions, Employer Statutory, Formula Audit).
    4. `2-Stage Lock & Outputs`: **Stage 1 (`Approved — Pre-Disbursement`)** → Download NEFT Bank File (auto-excluding `On-Hold` rows) + EPF ECR + ESI/PT/LWF → **Stage 2 (`Disbursed & Finalized` — immutable)** → Chunked AES-256 PDF Payslip publishing + Off-Cycle Hold Release tab.

### F. Recruitment (`Version 2 — Phased`)
- **Design Pattern:** Clean Kanban Candidate Pipeline (Applied → Screening → Interview → Offer → Hired) toggleable to Table View; Slide-Over Candidate Profile with Resume preview, Interview Scorecard panel, and 1-click *"Move to Pre-Joiner"* handoff.

### G. Performance Management (`Version 2 / 3 — Phased`)
- **Design Pattern:** Split-pane Review Workspace (Left: Weighted KPIs & Employee Self-Assessment; Right: Manager Rating & Feedback form with sticky calibration summary) + Appraisal History timeline linked to Compensation Revisions.

### H. Expense & Reimbursement (`MVP 1B`)
- **ESS Submission:** Mobile-friendly camera receipt capture + multi-line expense form with live policy-cap progress indicator (*₹2,400 / ₹5,000 monthly Travel cap*).
- **Finance Verification Queue:** Split-screen drawer (Left: zoomable Receipt PDF/Image; Right: Line-item approval/partial-approval controls + Payout selector: *Next Payroll* vs. *Off-Cycle Batch*).

### I. Exit Management (`MVP 1A HR Separation` / `1B Full ESS & Clearances`)
- **Exit Tracker:** Table of active separations showing LWD countdown, Notice Buyout/Shortfall days, and a 4-dot Clearance Progress indicator (`Mgr • IT • Fin • HR`).
- **Exit Detail Drawer:** Parallel department clearance sign-off cards, linked Asset Recovery checklist, 1-click *"Compute F&F Settlement"* handoff, and Relieving/Experience letter PDF downloads.

### J. Reports, Analytics & V2 AI Experiences (`MVP 1A` / `1B` / `V2 Scale`)
- **Report Library (`MVP 1A/1B`):** Categorized grid (*Workforce, Attendance, Leave, Payroll & Statutory, Expenses/Exit*) with instant search, universal filter bar (`Entity, Branch, Dept, Manager, Date Range`), live tabular preview, and RBAC-scoped `Export Excel / CSV / PDF` (heavy exports enqueue to `async_export_jobs` with toast download link).
- **AI Assistant & Conversational Analytics (`Version 2 — Scale Plan Only`):**
  - *Slide-Over AI Drawer (Desktop & Mobile PWA):* Role-aware suggested prompts (*"Employees with expiring docs"*, *"Summarize pending leaves"*, *"Explain our Sick Leave policy"*, *"Compare Q3 department attrition"*).
  - *Trust & Security UX:* Every policy answer displays clickable **Policy Document Source Citations**; every operational/analytics answer displays the **exact filter criteria & data period** translated by the LLM into validated FastAPI Report Engine parameters (zero raw SQL, zero fabricated metrics, PII masked before AWS Bedrock `ap-south-1` calls).
  - *Human-in-the-Loop Guardrail:* AI can draft communications/letters with a clear `AI Draft — Review Before Sending` badge; **autonomous execution of financial, payroll, or termination actions is strictly prohibited**, and all AI-assisted actions log `ai_assisted = true` in `audit_logs`.

---

## 4. Key Screen Wireframes (Desktop 1440px & Mobile 375px PWA)

### 4.1 Employee ESS Home (Desktop)
```text
+------------------------------------------------------------------------------+
| [Logo] ABsquareHR    [ Search employees, policies... (Ctrl+K) ]   [Bell] [Avatar]|
+------------------+-----------------------------------------------------------+
| Home (ESS)       | Good morning, Priya!  Wed, 16 Dec 2026 • Shift: 9:30-6:30 |
| My Attendance    |                                                           |
| My Leave         | +-------------------------+  +-------------------------+  |
| Payslips & Tax   | | ATTENDANCE              |  | LEAVE BALANCES          |  |
| Expenses (1B)    | | Status: Not Punched In  |  | CL: 4.5  SL: 6  EL: 11  |  |
| Profile & Docs   | | [  CLOCK IN (GPS)  ]    |  | [+ Apply Leave]         |  |
| Policies         | | ( ) Office  ( ) WFH     |  +-------------------------+  |
| HR Queries       | +-------------------------+                               |
|                  |                                                           |
|                  | +-------------------------+  +-------------------------+  |
|                  | | LATEST PAYSLIP (Nov 26) |  | MY RECENT REQUESTS      |  |
|                  | | Net Pay: [Show/Hide]    |  | • Leave (24-25 Dec) [Pending]
|                  | | [Download PDF] [Tax]    |  | • Reg (14 Dec) [Approved]| |
|                  | +-------------------------+  +-------------------------+  |
+------------------+-----------------------------------------------------------+
```

### 4.2 Monthly Payroll Run Wizard (Payroll Admin & Finance Checker)
```text
+------------------------------------------------------------------------------+
| Monthly Payroll: Dec 2026 | Pay Group: Salaried [v]   [Mode: LIVE | DRY-RUN] |
| Steps: (1) Cutoffs/YTD/Ad-Hoc -> (2) Validate -> (3) Review -> (4) 2-Stage Lock
+------------------------------------------------------------------------------+
| [Employees: 184 (2 On-Hold)] [Gross: ₹1.12Cr] [Statutory: ₹18.6L] [Net: ₹93.7L]
+------------------------------------------------------------------------------+
| PRE-PAYROLL CHECKS: [OK] Attendance Locked  [OK] YTD Opening Signed Off      |
|                     [!] 2 Warnings: Missing UAN (1), Backdated Arrears (3)   |
+------------------------------------------------------------------------------+
| Search Employee...  [Filter: Branch v] [Filter: On-Hold v] [Variance > 10%]  |
|------------------------------------------------------------------------------|
| Emp ID | Name       | Paid/LOP | Gross     | PF/ESI/PT/TDS | Net Pay  | Pay  |
| EMP012 | Rohan Das  | 31 / 0   | ₹85,000   | ₹12,450       | ₹72,550  | Ready|
| EMP045 | Sneha Iyer | 29 / 2   | ₹60,000   | ₹6,120        | ₹50,010  | Hold |
| EMP089 | Amit Verma | 31 / 0   | ₹95,000*  | ₹14,800       | ₹80,200  | Ready|
+------------------------------------------------------------------------------+
| (*Click row -> Slide-Over Payslip Breakdown | Hold items excluded from NEFT) |
|               [Run Sandbox Dry-Run]  [Recompute]  [Submit to Finance Checker]|
+------------------------------------------------------------------------------+
```

### 4.3 Mobile-First PWA ESS & Attendance (375px Smartphone)
```text
+------------------------------------+
| [=] ABsquareHR      [Bell] [Avatar]   |
+------------------------------------+
| [!] 1 Offline Punch Pending [Sync] |  <-- Shown only when IndexedDB queue > 0
|------------------------------------|
| Good morning, Priya                |
| Wed, 16 Dec • Shift 9:30 - 6:30    |
|                                    |
| +--------------------------------+ |
| |  ( ) Office   (o) WFH / Field  | |
| |  [  CLOCK IN (GPS + SELFIE) ]  | |  <-- Direct-to-S3 compressed selfie upload
| |  GPS: Verified (Within 120m)   | |
| +--------------------------------+ |
|                                    |
| Leave Balances                     |
| [CL: 4.5]   [SL: 6.0]   [EL: 11.0] |
| [ + Apply Leave ]                  |
|                                    |
| Latest Payslip (Nov 2026)          |
| Net: ₹ •••••• [Show] [PDF (Locked)]|  <-- AES-256 PDF (Password hint in email)
+------------------------------------+
| [Home] [Punch] [Leave] [Pay] [More]|
+------------------------------------+
```

### 4.4 Day-1 Interactive Setup Checklist & Unified Task Inbox
```text
+------------------------------------------------------------------------------+
| Welcome to ABsquareHR! Go Live in 4 Steps                    Progress: 2 / 4    |
+------------------------------------------------------------------------------+
| [x] 1. Legal Entity, Branch State & Statutory IDs (PAN, PF, ESI, PT)  [Edit] |
| [x] 2. Review Smart Default Shift, Leave & Salary Structure Templates [Edit] |
| [ ] 3. Bulk Import Employees & Mid-Year YTD Opening Balances (Excel)  [Start]|
| [ ] 4. Run Your First Sandbox Dry-Run Payroll (Zero Emails Sent)      [Test] |
+------------------------------------------------------------------------------+

+------------------------------------------------------------------------------+
| Unified Task & Action Inbox (9 Pending • 2 Overdue)                          |
| Tabs: [All (9)] [Approvals (5)] [Probation/Docs (2)] [Payroll Exceptions (2)]|
+------------------------------------------------------------------------------+
| [High • 3d] Leave     | Neha K.   | 24-26 Dec (3d EL, 0 sandwich) | [Approve]|
| [Med  • 1d] Regularize| Vikram S. | 14 Dec Missing Out-Punch      | [Approve]|
| [High •Due] Probation | Arjun M.  | Ends 20 Dec — Confirm/Extend  | [Review] |
| [Crit •Now] Payroll   | Dec Run   | 1 Missing Bank IFSC Blocker   | [Resolve]|
+------------------------------------------------------------------------------+
```

---

## 5. Implementation & Validation Deliverables Status (Deliverables 12, 13, 15, 16, 17)

Per Section 12 (*"Do not introduce dummy data as if it were actual production information; do not create non-functional buttons"*), the remaining **implementation and live-validation deliverables** execute directly on the real Next.js + FastAPI codebase during Sprint 1–4:
- **Deliverable 12 & 13 (Interactive Prototypes & Frontend Implementation):** Built directly as production React/Tailwind/Radix components in `apps/web/src/components/ui/` (Storybook/live component gallery + wired API pages).
- **Deliverable 15 (Accessibility Report):** Executed via `axe-core` + Playwright keyboard/contrast audits on the live frontend build (targeting 0 WCAG 2.2 AA violations).
- **Deliverable 16 (Responsive Design Validation Report):** Executed via Playwright viewport matrix (`1440px`, `1280px`, `768px`, `375px`) verifying zero horizontal overflow and ≥44px mobile touch targets.
- **Deliverable 17 (UI/UX Defect Register):** Populated from real visual/functional QA runs against the implemented screens.
