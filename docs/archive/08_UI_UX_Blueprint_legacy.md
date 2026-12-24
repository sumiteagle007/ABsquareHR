# Deliverable 8: UI/UX Blueprint

**Design Philosophy:** Built for **non-technical SME HR administrators, managers, and employees**. Clean, calm, high-contrast modern SaaS UI (BambooHR-level clarity) with progressive disclosure—advanced settings (Multi-Entity, Cost Centers, Custom Roles, Sandwich Rules) stay neatly tucked away until enabled.

---

## 1. Core UX Principles & Layout Shell
- **Consistent 3-Zone App Shell:**
  1. **Left Collapsible Sidebar (240px desktop / bottom tab bar on mobile PWA):** Role-filtered modules with badge counts for pending approvals/queries.
  2. **Top Utility Bar (56px):** Global Search (`Ctrl+K`), Entity Switcher *(only rendered if `multi_entity_enabled = true`)*, Quick-Add (`+`) shortcut, Notifications Bell, and User Profile / Role-View Switcher (e.g., toggle between *HR View* and *My ESS View*).
  3. **Main Content Canvas:** Page header with breadcrumbs + primary CTA, KPI summary strip (max 4 cards), filterable data table or clean tabbed detail view, and slide-over drawers for quick edits/approvals without losing list context.
- **Visual System:** Neutral light canvas (`#F8FAFC`), crisp white cards (`#FFFFFF`, 1px `#E2E8F0` border), single primary brand accent (Indigo/Teal), semantic status pills (Green = Approved/Paid, Amber = Pending/Warning, Red = Rejected/LOP/Error, Slate = Draft/Locked), tabular numerals (`tabular-nums`) for all currency/attendance figures.

---

## 2. Role-Specific Navigation & Experiences

| Experience | Primary Sidebar Modules | Key Dashboard Widgets |
| :--- | :--- | :--- |
| **Platform Super Admin** | Tenants, Subscriptions & Billing, Statutory Rule Packs, Support Access Requests, System Health, Platform Audit | Active Tenants, MRR, Trials Expiring, Pending Statutory Pack Validations, Active Support Sessions |
| **Company Owner** | Dashboard, Organization, Roles & Workflows, People, Payroll & Compensation Summary, Reports, Billing & Subscription, Support Access, Audit Logs | Total Headcount, Monthly Payroll Cost & MoM Delta, Attrition %, Pending High-Value Approvals, Seat Utilization |
| **Company Admin** | Dashboard, Organization, Roles & Workflows *(non-payroll)*, People *(non-comp)*, Attendance & Leave Policies, Billing & Subscription, Support Access, Audit Logs | Total Headcount, Setup Checklist Progress, Seat Utilization, Pending Org/Policy Tasks *(Payroll & CTC strictly hidden unless explicitly granted by Owner)* |
| **HR (Head / Executive)** | Dashboard, People (Directory, Pre-Joiners *(1B)*, Exits), Attendance, Leave, Policies & Announcements, HR Queries, Reports | Today's Attendance Split, Onboarding in Progress *(1B)*, Probation/Doc Expiries (Next 30d), Open HR Queries, Pending Leave/Exit Actions |
| **Payroll & Finance** | Dashboard, Run Payroll, Salary Structures, Tax Proofs (POI), Loans & Advances, Expenses Verification *(1B)*, Statutory Returns, Reports | Current Pay-Run Checklist Progress, Pre-Payroll Exceptions, Pending Expense Verifications *(1B)*, Statutory Due-Date Reminders |
| **Manager / Team Leader** | My Team Dashboard, Approvals Inbox, Team Attendance & Roster *(1B)*, Team Leave Calendar, My ESS | Pending Approvals (1-click drawer), Who's Out Today, Team Late/Missing Punches, Upcoming Team Probations |
| **Employee (ESS / Mobile PWA)** | Home, My Attendance, My Leave, Payslips & Tax, Expenses *(1B)*, My Profile & Docs, Policies & Queries | Giant Clock-In/Out Card (GPS/Selfie), Leave Balance Cards, Latest Payslip Download, My Requests Tracker, Company Announcements |

---

## 3. Key Screen Wireframes

### 3.1 Employee ESS Home (Desktop & Mobile-Responsive PWA)
```text
+------------------------------------------------------------------------------+
| [Logo] ABsquareHR    [ Search employees, policies... (Ctrl+K) ]   [Bell] [Avatar]|
+------------------+-----------------------------------------------------------+
| Home (ESS)       | Good morning, Priya!  Wed, 16 Dec 2026 • Shift: 9:30-6:30 |
| My Attendance    |                                                           |
| My Leave         | +-------------------------+  +-------------------------+  |
| Payslips & Tax   | | ATTENDANCE              |  | LEAVE BALANCES          |  |
| Expenses         | | Status: Not Punched In  |  | CL: 4.5  SL: 6  EL: 11  |  |
| Profile & Docs   | | [  CLOCK IN (GPS)  ]    |  | [+ Apply Leave]         |  |
| Policies         | | ( ) Office  ( ) WFH     |  +-------------------------+  |
| HR Queries       | +-------------------------+                               |
|                  |                                                           |
|                  | +-------------------------+  +-------------------------+  |
|                  | | LATEST PAYSLIP (Nov 26) |  | MY RECENT REQUESTS      |  |
|                  | | Net Pay: [Show/Hide]    |  | • Leave (24-25 Dec) [Pending]
|                  | | [Download PDF] [Tax]    |  | • Fuel ₹1,200 [Verified]|  |
|                  | +-------------------------+  +-------------------------+  |
|                  |                                                           |
|                  | ANNOUNCEMENTS: "2027 Holiday Calendar Published" [Read]   |
+------------------+-----------------------------------------------------------+
```

### 3.2 Monthly Payroll Run Wizard (Payroll Admin & Finance Checker)
*Supports **Sandbox Dry-Run Mode** (amber watermark, zero side-effects, purgeable) and **2-Stage Lock** (`Approved Pre-Disbursement` → `Disbursed & Finalized`).*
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
| (*Click row for Payslip Breakdown & Variance | Hold items excluded from NEFT)|
|               [Run Sandbox Dry-Run]  [Recompute]  [Submit to Finance Checker]|
+------------------------------------------------------------------------------+
```

### 3.3 Mobile-First PWA ESS & Attendance Screen (375px Smartphone)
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

### 3.4 Day-1 Interactive Setup Checklist (New Tenant Admin)
```text
+------------------------------------------------------------------------------+
| Welcome to ABsquareHR! Go Live in 4 Steps                    Progress: 2 / 4    |
+------------------------------------------------------------------------------+
| [x] 1. Legal Entity, Branch State & Statutory IDs (PAN, PF, ESI, PT)  [Edit] |
| [x] 2. Review Smart Default Shift, Leave & Salary Structure Templates [Edit] |
| [ ] 3. Bulk Import Employees & Mid-Year YTD Opening Balances (Excel)  [Start]|
| [ ] 4. Run Your First Sandbox Dry-Run Payroll (Zero Emails Sent)      [Test] |
+------------------------------------------------------------------------------+
```

### 3.5 Unified Approvals Inbox (Manager / HR / Finance)
```text
+------------------------------------------------------------------------------+
| Approvals Inbox (7 Pending)                                                  |
| Tabs: [All (7)] [Leave (3)] [Attendance (2)] [Expenses (2)] [Exits (0)]      |
+------------------------------------------------------------------------------+
| [ ] Leave     | Neha K.   | 24-26 Dec (3d EL, incl. 0 sandwich) | [Approve][x]|
| [ ] Regularize| Vikram S. | 14 Dec Missing Out-Punch (6:45 PM)  | [Approve][x]|
| [ ] Expense   | Arjun M.  | Client Travel ₹3,450 [View Receipt] | [Approve][x]|
+------------------------------------------------------------------------------+
| Bulk Action Bar (when checked): [Approve Selected (2)]  [Reject with Reason] |
+------------------------------------------------------------------------------+
```

---

## 4. Standard Interaction Patterns (Tables, Filters, Empty States, Errors)

- **Data Tables:** Sticky headers, server-side pagination (25/50/100 rows), column sorting, saved filter chips (`Branch`, `Department`, `Status`, `Date Range`), and RBAC-gated `Export Excel/CSV` button.
- **Forms:** Multi-section vertical forms with inline Zod validation on blur, clear required indicators, helpful SME microcopy dynamically populated from the active statutory rule version (e.g., *"EPF wage ceiling defaults to the active statutory ceiling unless Actual Basic is selected"*), and unsaved-changes guard.
- **Empty States:** Never show a blank table—always display an icon, 1-sentence explanation, and a direct CTA (e.g., *"No employees added yet. Import via Excel or add your first employee."* → `[Import Excel]` `[+ Add Employee]`).
- **Error Messages:** Human-readable, actionable guidance in business language—never raw HTTP/SQL errors:
  - *Bad:* `400 Constraint Violation: overlap_comp_date`
  - *Good:* *"Effective date 01 Nov 2026 overlaps with an existing salary revision. Choose a date after 01 Oct 2026 or edit the existing revision."*
- **Access Restrictions:** Unauthorized routes hide sidebar items and display a clean *"You don't have permission to view this section — contact your Company Admin"* state (backed by strict HTTP `403` API enforcement).
- **Duplicate-Submit Protection, Accessibility & Session Expiry:** All mutating actions (Punch, Leave, Expense, Payroll Lock) lock their primary CTA (`isPending` spinner + `Idempotency-Key`) to prevent double-clicks; all UI components target **WCAG 2.1 AA** contrast & keyboard navigation; JWT session expiry opens an inline re-authentication modal that preserves unsaved form drafts.
