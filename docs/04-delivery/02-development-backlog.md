# Deliverable 12: Development Backlog *(v2.0 — Staged MVP 1A / 1B + V2 Seed)*

**Complexity Scale:** `XS` (1–2 pts, ~1 day) • `S` (3 pts, ~2–3 days) • `M` (5 pts, ~1 week) • `L` (8 pts, ~1.5–2 weeks) • `XL` (13 pts, ~2–3 weeks)  
**Priority:** `P0 (1A)` (MVP 1A Launch Core) • `P1 (1B)` (MVP 1B Fast-Follow) • `P2` (Version 2)

---

## Epic 1: Platform Foundation, Multi-Tenancy & Billing (`EP-01`)
*Dependencies: None (Sprint 1–3 Foundation)*

| Story ID | Feature / User Story | Key Acceptance Criteria | Priority | Size |
| :--- | :--- | :--- | :---: | :---: |
| `ST-101` | AWS `ap-south-1` IaC (Terraform), VPC, RDS PostgreSQL 16 + PgBouncer, Redis, S3, ECS Fargate & Expand-and-Contract CI Migration Linter | Automated deploy to `dev`/`staging`; pre-deploy ECS Alembic task with `pg_advisory_lock` + `lock_timeout = 5s`; zero public S3 access. | P0 (1A) | L |
| `ST-102` | Global `identities` + `tenant_memberships` + Fail-Closed `FORCE RLS` & Composite `(tenant_id, id)` FKs | Non-owner DB role; `STABLE app.current_tenant_id()` (`InitPlan`); `USING` + `WITH CHECK`; `queryClient.clear()` on workspace switch; cross-tenant test suite passes 100%. | P0 (1A) | L |
| `ST-103` | Auth, JWT Rotation, Sub-Second `auth_version` Redis Revocation & Global/Role MFA | Argon2id hashing; 15m JWT with `av` checked against Redis (<1ms); MFA enforced if identity or target role requires it. | P0 (1A) | M |
| `ST-104` | Self-Serve Signup, Plan Tiers, Active+Paid Seat Metering, Razorpay GST Billing & Day-1 Setup Checklist | Base fee (≤25 seats) + PEPM on unique active + paid-in-month employees; idempotent webhooks; GST PDF invoice; interactive 4-step Day-1 Setup Checklist. | P0 (1A) | L |
| `ST-105` | Consent-Based Support Access, Immutable Audit Log & 1-Click Tenant Data Takeout Export | Zero default tenant access; 4h/24h revocable grant; append-only `audit_logs`; async Tenant Data Takeout ZIP (`P1 (1B)`). | P0 (1A) / P1 (1B) | M |

---

## Epic 2: Org Structure, RBAC & Workflow Builder (`EP-02`)
*Dependencies: `EP-01`*

| Story ID | Feature / User Story | Key Acceptance Criteria | Priority | Size |
| :--- | :--- | :--- | :---: | :---: |
| `ST-201` | Multi-Entity Data Model (`Tenant → Legal Entity`) with Single-Entity UI Default | Single-entity UI hides entity dropdown; Growth/Scale toggle unlocks multi-entity with distinct PAN/TAN/PF/ESI/PT registrations. | P0 (1A) | M |
| `ST-202` | Branches (State/GPS/IP), Departments/Sub-Depts, Designations & Optional Org Toggles | State mapping drives PT/LWF/Holidays; Grades, Cost Centers, Dotted-Line Manager & Categories toggleable in Org Settings. | P0 (1A) | M |
| `ST-203` | 11 Default RBAC Templates (Tuple `(perm, scope)` Evaluator, No-Privilege-Escalation, Split KYC/Tax Docs) + Custom Role Builder UI (1B) | Zero cross-role scope leak; Company Admin cannot grant unheld Payroll/Comp perms; `emp.documents.tax_proofs` accessible to Finance; Custom Role Builder UI in 1B. | P0 (1A) / P1 (1B) | L |
| `ST-204` | Polymorphic Runtime `approval_instances` & **Unified Task Inbox** (1A) + Conditional Workflow Builder UI, **Dry-Run Simulator** & OOO Delegation (1B) | `approval_instances` (no self-approval, SLA timers, `workflow_version` pin) + Unified Task Inbox (priority, due dates, aging, probation/doc/payroll-exception queues) in 1A; Conditional Builder + Dry-Run Simulator in 1B. | P0 (1A) / P1 (1B) | L |
| `ST-205` | No-Code Custom Fields Admin UI (`custom_fields_jsonb` seeded in 1A) | HR creates Text/Number/Date/Dropdown custom fields with validation & report export support. | P1 (1B) | M |

---

## Epic 3: Employee Master & Digital Onboarding (`EP-03`)
*Dependencies: `EP-02`*

| Story ID | Feature / User Story | Key Acceptance Criteria | Priority | Size |
| :--- | :--- | :--- | :---: | :---: |
| `ST-301` | Employee Master CRUD + KMS-Encrypted Sensitive Data + Configurable Auto-ID Series | Separate `employee_sensitive_data` table; `(tenant_id, membership_id)` FK; masked Aadhaar (last 4 only); configurable ID prefixes per entity/type + manual override. | P0 (1A) | L |
| `ST-302` | Effective-Dated Job History (`pay_group_id`) & Compensation History Timelines + Appraisal History Tab | Non-overlapping `effective_from`/`effective_to` dates; promotions/transfers, pay-group changes & backdated salary revisions tracked immutably. | P0 (1A) | M |
| `ST-303` | Bulk Excel Import Wizard (Employees, Salary & Opening Leave Balances) | Template download, async Celery validation preview with row-level error report, idempotent commit. | P0 (1A) | M |
| `ST-304` | Pre-Joiner Self-Service KYC Portal & One-Click Convert to Employee | Expiring invite link, doc upload/rejection loop, auto-ID generation & ESS login creation on conversion. | P1 (1B) | M |
| `ST-305` | Probation/Doc Expiry Alerts & HR Letters (1A) + Onboarding Checklists, Asset Register & **Disciplinary/Compliance Records** (1B) | Celery Beat 30/15/7-day alerts & branded HR letters in 1A; task templates, asset serial tracking & HR-Head/Owner restricted `employee_disciplinary_records` in 1B. | P0 (1A) / P1 (1B) | M |

---

## Epic 4: Attendance & Workforce Management (`EP-04`)
*Dependencies: `EP-02`, `EP-03`*

| Story ID | Feature / User Story | Key Acceptance Criteria | Priority | Size |
| :--- | :--- | :--- | :---: | :---: |
| `ST-401` | Web Punch (IP Whitelist) + Mobile PWA Punch (GPS, Geo-Fence, Direct-to-S3 Selfie, Offline IndexedDB Queue, WFH, Field) | Immutable raw punches in UTC + branch TZ; client-resized selfie uploads directly to private S3 via pre-signed PUT; iOS-safe IndexedDB sync + >5m drift manager review flag. | P0 (1A) | L |
| `ST-402` | Biometric CSV/Excel Import & Idempotent Scoped REST Push API | Configurable column-mapping CSV uploader + API key push endpoint with `UNIQUE (tenant_id, employee_id, punch_time_utc, source)` deduplication. | P0 (1A) | M |
| `ST-403` | Shift Engine (Fixed & Night Cross-Midnight in 1A; Rotational Rosters in 1B) & Branch Holiday Calendars | Accurate overnight punch attribution; fixed & alternating Saturday weekly-off rules; bulk weekly/monthly rotational rosters in 1B. | P0 (1A) / P1 (1B) | L |
| `ST-404` | Policy Cascade Engine (`Employee > Dept > Branch > Company`), Punch-Pairing Mode, Grace/Penalties & Overtime | Configurable `first_last` vs. `paired_hours` (odd punch → `missing_punch`), late/early penalties, Full/Half-day thresholds, and Manager-approved OT (Payroll Pay or Comp-Off). | P0 (1A) | L |
| `ST-405` | Attendance Regularization, Missing Punch Workflow & Monthly Pay-Group Cutoff Lock | Monthly regularization cap, `ApprovalService` routing, auto-recomputation, and hard attendance lock feeding Paid Days/LOP/OT to Payroll. | P0 (1A) | M |

---

## Epic 5: Leave Management (`EP-05`)
*Dependencies: `EP-02`, `EP-03`, `EP-04`*

| Story ID | Feature / User Story | Key Acceptance Criteria | Priority | Size |
| :--- | :--- | :--- | :---: | :---: |
| `ST-501` | Leave Types, Indian Default Templates & Eligibility Rules | CL/SL/EL/Comp-Off/Maternity/Paternity/LWP + custom types; probation, tenure, gender, and marital eligibility enforced. | P0 (1A) | M |
| `ST-502` | Append-Only `leave_ledger` + `SELECT FOR UPDATE` Balance Cache, Accrual Scheduler & Nightly Integrity Check | All mutations flow through `LeaveLedgerService` with `idempotency_key`; zero double-spend; nightly Celery reconciliation alerts Sentry on any drift. | P0 (1A) | L |
| `ST-503` | Leave Request Engine (Sandwich Rules, Half-Day, Attachments, Cancellation & Team Calendar) | Real-time net chargeable days preview incl. sandwich days; Comp-Off expiry; cancellation restores balance via ledger before payroll lock; audited HR adjustments. | P0 (1A) | L |

---

## Epic 6: Payroll Management & Effective-Dated India Statutory Engine (`EP-06`)
*Dependencies: `EP-03`, `EP-04`, `EP-05`, `EP-07`, `EP-08`*

| Story ID | Feature / User Story | Key Acceptance Criteria | Priority | Size |
| :--- | :--- | :--- | :---: | :---: |
| `ST-601` | Pay Groups, Formula-Based Salary Structure Builder (Safe AST Parser) & Mid-Year YTD / Form 12B Migration Wizard | Custom attendance cutoffs per pay group; mid-month transfer segmentation with combined statutory deduplication; 3-layer YTD validation + Owner/Finance digital sign-off. | P0 (1A) | L |
| `ST-602` | Effective-Dated Compliance Rule Engine + Statutory Rounding (EPF, ESI, State PT, State LWF, Old/New TDS, Gratuity) | Zero hardcoded rates; centrally versioned rule packs + statutory rounding rules; passes 100+ CA Golden Test Pack scenarios with ₹0.00 variance. | P0 (1A) | XL |
| `ST-603` | Async Monthly Payroll Run Engine (Normalized `payroll_item_lines`, Ad-Hoc Inputs, LOP, Arrears, Loans, Holds/Off-Cycle Release, F&F) | Range-partitioned `payroll_item_lines`; `on_hold` excluded from NEFT & released later via `disbursement_batches` without double-taxing; 500 employees in ≤30s. | P0 (1A) | XL |
| `ST-604` | Sandbox Dry-Run Mode, Pre-Payroll Validation, MoM Variance Reconciliation & 2-Stage Lock Governance | `is_dry_run = true` watermarked sandbox with hard side-effect guard; Stage 1 `Approved (Pre-Disbursement)` (Owner+MFA unlockable) → Stage 2 `Disbursed & Finalized` (immutable). | P0 (1A) | L |
| `ST-605` | Employee Tax Portal (ESS Regime, ITD, POI Verification via `emp.documents.tax_proofs`, Form 12BB) | Employees select Old/New regime, upload proofs; Finance verifies; monthly TDS auto-recalculates dynamically. | P0 (1A) | L |
| `ST-606` | Chunked AES-256 Password-Protected PDF Payslips, Bank Transfer Files & Statutory Return Exports (ECR/ESI in 1A; 24Q/Form 16 in 1B) | Celery 25-employee chunked PDF rendering + AES-256 password protection (formula hint only in email); NEFT files + EPF ECR/ESI/PT/LWF in 1A; Form 24Q & Form 16 in 1B. | P0 (1A) / P1 (1B) | L |

---

## Epic 7: ESS Portal, Expenses, Exit & Reporting (`EP-07`)
*Dependencies: `EP-03`, `EP-04`, `EP-05`, `EP-06`*

| Story ID | Feature / User Story | Key Acceptance Criteria | Priority | Size |
| :--- | :--- | :--- | :---: | :---: |
| `ST-701` | Mobile-First (375px PWA) ESS Dashboard, Approval-Gated Profile Updates & Unified Request Tracker | PWA manifest, instant vs. HR-approved profile fields, privacy-safe Directory & Org Chart, unified My Requests status view. | P0 (1A) | L |
| `ST-702` | Targeted Announcements, Policies/SOPs Library (Read-Ack) & Lightweight HR Query Tickets | Scoped announcements, timestamped policy acknowledgment report, categorized HR query inbox (`Open → In Progress → Resolved`). | P0 (1A) | M |
| `ST-703` | Payroll-Linked Expense & Reimbursement Module | Expense categories with policy caps, photo/PDF receipts, Manager → Finance verification, auto-pull into Payroll or off-cycle payout. | P1 (1B) | M |
| `ST-704` | Exit Management (HR Separation & F&F in 1A; ESS Resignation, Notice Buyout, Parallel Clearances & Letters in 1B) | HR separation + F&F in 1A; ESS resignation, notice buyout, IT/Finance/Manager clearances + asset recovery, Relieving/Experience letters & LWD `auth_version` revocation in 1B. | P0 (1A) / P1 (1B) | L |
| `ST-705` | Role-Based Dashboards, Global Search, **Activity Log / Table Column Resizing / Storybook** (1A), **Optional Dark Theme** (1B) & 25+ Standard Reports | 5 role-specific dashboards; RBAC-scoped `Ctrl+K` search; Storybook + Activity Log + column resizing in 1A; Optional Dark Theme + expense/exit reports in 1B. | P0 (1A) / P1 (1B) | L |
| `ST-706` | Event-Driven Notification Engine (In-App + Amazon SES Email) | Configurable templates, real-time bell notifications, reliable async email delivery with retry & bounce handling. | P0 (1A) | M |

---

## Epic 8: Version 2 Seed Backlog (`EP-08` — *Post-MVP*)
| Story ID | Feature | Priority | Size |
| :--- | :--- | :---: | :---: |
| `ST-801` | Recruitment & ATS (Manpower Requisitions, Careers Page, Pipeline, Interviews, Offers) | P2 | XL |
| `ST-802` | Core Performance Management (Goals/KPIs, Review Cycles, Self/Manager Ratings, Increment Link) | P2 | XL |
| `ST-803` | Real-Time Biometric Sync Agent (eSSL/ZKTeco/Matrix) & Native iOS/Android Mobile Apps | P2 | XL |
| `ST-804` | Direct Bank-API Payouts (RazorpayX/Cashfree), Tally/Zoho Books Sync & Public REST APIs/Webhooks | P2 | L |
| `ST-805` | Custom Report Builder, Scheduled Email Reports, SMS/WhatsApp Alerts & Enterprise SSO (SAML/OIDC) | P2 | L |
| `ST-806` | **AI Assistant (Read-Only Policy Q&A + RBAC Tool-Calling Search) & Conversational Analytics (NL → Validated Filter JSON)** on AWS Bedrock `ap-south-1` *(Scale Plan — zero raw SQL, PII-masked, human-confirmed drafts only, AI audit trail)* | P2 | XL |
