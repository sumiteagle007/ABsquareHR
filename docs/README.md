# ABsquareHR — Product Blueprint Index, Decision Log & Traceability Matrix *(v2.0 Hardened Baseline)*

This folder contains the complete, development-ready, red-team hardened **Product Discovery & Architecture Blueprint (v2.0)** for **ABsquareHR**, a commercial multi-tenant SaaS HRMS built for Indian SMEs (25–250 employees primary; 10–1,000+ scalable) and architected for future international expansion.

For the items required to set up a new company workspace, and why each one matters, see [workspace-setup-guide.md](workspace-setup-guide.md).

---

## 1. Blueprint Architecture & Deliverables Index

Organized into **4 clean, role-owned pillars** with zero duplicate sources of truth:

### `01-product/` — Product Strategy, Requirements & Workflows *(PM / BA)*
| File | Contents |
| :--- | :--- |
| [01-product-vision-and-benchmark.md](01-product/01-product-vision-and-benchmark.md) | Product Vision, ICP, Positioning & 5-Competitor Benchmark Analysis |
| [02-business-requirements-brd.md](01-product/02-business-requirements-brd.md) | Business Objectives (`BO-01`–`BO-05`), Stakeholders, MVP 1A/1B Scope & Business Rules |
| [03-product-requirements-prd.md](01-product/03-product-requirements-prd.md) | Complete PRD (`REQ-PLT-001`–`REQ-CAP-005`), User Stories, AC & Edge Cases |
| [04-process-flow-diagrams.md](01-product/04-process-flow-diagrams.md) | End-to-End Mermaid Workflows (Onboarding, Attendance, Leave, Payroll, Expenses, PMS, Exit) |

### `02-architecture/` — System, Data, Security & NFRs *(Architect / Backend / DBA)*
| File | Contents |
| :--- | :--- |
| [01-system-architecture.md](02-architecture/01-system-architecture.md) | Python/FastAPI + Next.js PWA + PG16 `FORCE RLS` + 4 Celery Queues + AWS `ap-south-1` |
| [02-database-design.md](02-architecture/02-database-design.md) | Multi-Tenant ERD, Complete Table Catalog, `btree_gist` Constraints & RLS Policies |
| [03-rbac-permission-matrix.md](02-architecture/03-rbac-permission-matrix.md) | 11 Roles × All Modules, Tuple `(perm, scope)` Eval, No-Privilege-Escalation & Field Guardrails |
| [04-non-functional-requirements.md](02-architecture/04-non-functional-requirements.md) | Security, DPDP Privacy & Data Takeout, Performance SLAs, DR & Zero-Downtime Migrations |

### `03-design/` — Unified Enterprise UI/UX & Design System *(Design / Frontend)*
| File | Contents |
| :--- | :--- |
| [01-ux-research-visual-identity-tokens.md](03-design/01-ux-research-visual-identity-tokens.md) | 7+6 SaaS Benchmarks, Precision Slate/Indigo Visual Identity, Typography & Light/Dark CSS Tokens |
| [02-component-library-and-interactions.md](03-design/02-component-library-and-interactions.md) | 28 Reusable Components × 8 States, Command Palette, Keyboard Shortcuts, Tables & WCAG 2.2 AA |
| [03-app-shell-roles-wireframes-and-modules.md](03-design/03-app-shell-roles-wireframes-and-modules.md) | Desktop/Mobile PWA Shell, 5 Role Experiences, 10 Module Blueprints, ASCII Wireframes & V2 AI UX |

### `04-delivery/` — Roadmap, Backlog, QA & Independent Audit *(Tech Lead / QA / CTO)*
| File | Contents |
| :--- | :--- |
| [01-product-roadmap.md](04-delivery/01-product-roadmap.md) | MoSCoW Phasing: MVP 1A (Months 1–4.5), MVP 1B (Months 5–7), V2 (AI/ATS/PMS), V3 |
| [02-development-backlog.md](04-delivery/02-development-backlog.md) | Epics (`EP-01`–`EP-08`), Stories (`ST-101`–`ST-806`), Acceptance Criteria & Complexity |
| [03-testing-strategy.md](04-delivery/03-testing-strategy.md) | 100+ CA Payroll Golden Pack, Fail-Closed RLS & Tuple RBAC Suites, Load Tests & CI Gates |
| [04-cto-audit-report-and-rtm.md](04-delivery/04-cto-audit-report-and-rtm.md) | Independent CTO Audit (`BUG-001`–`BUG-012`), Weighted Score & Full Requirement-by-Requirement RTM |

*(Superseded historical drafts are preserved in `archive/`.)*

---

## 2. Complete Product Discovery Decision Log (`D-001` – `D-028`)

| Decision ID | Category | Locked Product Decision |
| :---: | :--- | :--- |
| **`D-001`** | Strategy | Primary launch segment: **Growing Indian SMEs (25–250 employees)** across Services, Tech/IT, Agencies, and Light Manufacturing/Distribution *(easy setup for 10–50; scalable to 1,000+)*. |
| **`D-002`** | Positioning | Core competitive wedge: **Modern UX + Reliable Indian Payroll & Statutory Compliance + Transparent SME Pricing**. |
| **`D-003`** | Monetization | **Pure Multi-Tenant SaaS** with **Tiered Base Fee (covering up to 25 employees) + PEPM** across 3 plans (Starter, Growth, Scale); optional dedicated enterprise instances architected for future. |
| **`D-004`** | Org Structure | **Multi-Entity ready in data model (`Tenant → Legal Entity`) from Day 1**, single-entity UI by default; multi-entity unlockable on Growth/Scale tiers. |
| **`D-005`** | Org Structure | **Lean Core Org** (Branches mapped to State/Country, Departments + optional Sub-Depts/Teams, Designations, Primary Manager, Employment Types) + **Optional Growth Toggles** (Grades, Cost Centers, Dotted-Line Manager, Employee Categories). |
| **`D-006`** | RBAC | **11 Pre-Built Role Templates + Multi-Role Assignment + Custom Role Builder** (`V/C/E/A/X/D`) + **Data-Level Scoping** + strict **Sensitive-Data Guardrails** (CTC, Bank, Statutory IDs, Payroll). |
| **`D-007`** | Governance | **Zero default tenant data access** for Platform Super Admins; customer-approved, time-bound, revocable **Support Access** with immutable audit logging visible to the tenant. |
| **`D-008`** | Employee Mgmt | **Complete Effective-Dated Employee Master** in MVP (Auto-ID, Bulk Excel Import, Job & Comp History, Probation/Contract Alerts, Document Vault + Expiry Alerts, HR Letters); E-Signature & BGV in V2. |
| **`D-009`** | Onboarding/ATS | **Digital Onboarding (Pre-Joiner KYC Portal, Convert to Employee, Checklists, Asset Allocation)** in MVP; **Full Recruitment/ATS** in Version 2. |
| **`D-010`** | Attendance | **Web (optional IP whitelist) + Mobile-Responsive PWA (GPS, Geo-Fencing, Selfie, WFH, Field) + Biometric CSV/REST Push API Bridge** in MVP *(no physical biometric device available now)*; Real-Time Biometric Sync Agent & Native Mobile Apps in V2. |
| **`D-011`** | Shifts & Rules | **Full Configurable Attendance & Shift Policy Engine** in MVP with precedence cascade (`Employee > Dept > Branch > Company`): Fixed, Night, Rotational shifts, Grace/Penalties, Full/Half-day hours, Alternating Weekly Offs, Branch Holidays, OT (Pay or Comp-Off), Regularization. |
| **`D-012`** | Leave Mgmt | **Full Configurable Leave Engine** in MVP: Indian defaults + custom types, upfront/pro-rata accruals, eligibility filters, carry-forward/encashment, Sandwich rules, Comp-Off expiry, attachment triggers, Team Leave Calendar, cancellation, audited HR adjustments. |
| **`D-013`** | Payroll Engine | **Complete Monthly Payroll Engine** in MVP: formula salary structures, LOP/reversals, pro-rata, automatic arrears, Loans/Advances, F&F Settlement, MoM Reconciliation, Maker-Checker Lock/Reopen, PDF Payslips, Bank Transfer files; Direct Bank-API & Tally/Zoho Books live sync in V2. |
| **`D-014`** | India Statutory | **Effective-Dated India Statutory Compliance Engine** (EPF, ESI, State PT, State LWF, Old/New TDS, Gratuity — zero hardcoded rates) + **ESS Tax Portal** (ITD/POI/12BB) + **Upload-Ready Files** (ECR, ESI, PT/LWF, Form 24Q, Form 16 Part B + Part A merge) in MVP; international packs in V3. |
| **`D-015`** | ESS Portal | **Full Core ESS** in MVP: mobile-responsive dashboard, approval-gated profile updates, unified My Requests tracker, targeted Announcements, Policies + Read-Ack, privacy-safe Directory/Org Chart, lightweight HR Query Tickets; SLA Helpdesk in V2. |
| **`D-016`** | Performance | **Appraisal & Promotion History** in Employee Profile in MVP; **Core PMS (Goals/KPIs, Quarterly/Annual Reviews, Ratings, Increment Recommendations)** in Version 2 (Scale Plan); **360° & PIPs** in Version 3. |
| **`D-017`** | Expenses | **Lightweight Payroll-Linked Expense & Reimbursement** in MVP (Categories, Policy Limits, Receipts, Manager → Finance verification, Payroll/off-cycle payout); Receipt OCR, mileage/per-diem, travel advances & multi-currency in V2. |
| **`D-018`** | Exit Mgmt | **End-to-End Core Exit, Clearance & F&F Workflow** in MVP (ESS Resignation/HR Separation, Notice Buyout/Recovery, Parallel Clearances & Asset Recovery, F&F Trigger, Relieving/Experience Letters, LWD access revocation); Exit Surveys & Alumni Portal in V2. |
| **`D-019`** | Reports | **Role-Based Dashboards + 25+ Standard Reports (RBAC-scoped Excel/CSV/PDF)** in MVP; **Custom Report Builder & Scheduled Email Reports** in Version 2. |
| **`D-020`** | Platform Caps | **Core Configurability** in MVP (Conditional Multi-Step Workflow Builder + Delegation, Custom Fields, In-App & Email Alerts, Global Search, Immutable Audit Trail, Bulk Import Wizards, SaaS GST Billing, i18n-ready English UI); SMS/WhatsApp, Public APIs/Webhooks & Dashboard Layouts in V2; Multi-Language UI in V3. |
| **`D-021`** | Tech Stack | **Python (FastAPI) + React/Next.js (TypeScript, Tailwind CSS) + PostgreSQL 16 (RLS) + Redis/Celery + AWS S3 on AWS India (`ap-south-1`)**; mandatory MFA for Admin/Payroll/Finance; India DPDP controls; Enterprise SSO in V2. |
| **`D-022`** | MVP Staging | **Staged MVP 1A (Months 1–4.5 Launch Core) & MVP 1B (Months 5–7 Fast-Follow):** Schema & service contracts built once in 1A; Custom Role/Workflow/Field Builder UIs, Pre-Joiner Portal, Rotational Shifts, Expenses, Exit Clearances, Form 24Q/16 & Tenant Data Takeout ship in 1B without rework. |
| **`D-023`** | Payroll Hardening | Add `pay_groups`, mid-year **YTD & Form 12B Migration** (3-layer validation + sign-off), `payroll_adhoc_inputs`, **Salary Hold + Off-Cycle Disbursement** (no double tax), **Sandbox Dry-Run Mode**, **2-Stage Lock** (`Approved Pre-Disbursement` vs. immutable `Disbursed & Finalized`), statutory rounding rules, normalized **`payroll_item_lines`**, and chunked **AES-256 Password-Protected PDF Payslips**. |
| **`D-024`** | Identity, RLS & RBAC Hardening | Global **`identities`** decoupled from **`tenant_memberships`** (`auth_version` Redis <1s revocation); fail-closed **`FORCE RLS`** (`STABLE app.current_tenant_id()`, `USING` + `WITH CHECK`, composite `(tenant_id, id)` FKs, PgBouncer transaction pooling); **Tuple-Based `(perm, scope)` RBAC**, **No-Privilege-Escalation Rule**, and split `emp.documents.kyc` vs. `emp.documents.tax_proofs`. |
| **`D-025`** | Ledger, Approvals & Attendance Hardening | Append-only **`leave_ledger`** (`SELECT FOR UPDATE` ACID lock + nightly integrity check); polymorphic runtime **`approval_instances`**; configurable **Punch-Pairing Mode**, **Offline IndexedDB PWA Queue** (iOS Safari safe + >5m drift review flag), **Direct-to-S3 Pre-Signed PUT Selfies**, and idempotent biometric deduplication. |
| **`D-026`** | Ops & Portability | Pre-deploy ECS **Expand-and-Contract Alembic** task (CI linter + `pg_advisory_lock` + `lock_timeout = 5s`); SaaS seat metering on **unique active + paid-in-month employees**; **1-Click Tenant Data Takeout Export** (DPDP portability). |
| **`D-027`** | CTO Audit Hardening | Closed `BUG-002`–`BUG-012`: DB-level `SET TRANSACTION READ ONLY` + live expiry check for Support Access; 100% composite `(tenant_id, id)` FKs & `*_membership_id`; 8 supporting tables added; PostgreSQL `btree_gist` non-overlapping date constraints; workflow self-approval block, SLA escalation, fallback & `workflow_version` pin; 4 isolated Celery queues (`critical_payroll`, `pdf_exports`, `notifications`, `bulk_imports`); cross-month leave split, `Decimal` rounding order & `pay_group.day_calc_basis`; Owner vs. Admin nav separation & S3 malware quarantine. |
| **`D-028`** | 2026 UX & AI Phasing | Added **Unified Task & Action Inbox** (aging/priority/due dates + probation/doc/payroll-exception items), **Activity Log (#28)**, **Table Column Resizing** & **Storybook** to **MVP 1A**; added **Disciplinary/Compliance Records**, **Optional Dark Theme** & **Workflow Dry-Run Simulator** to **MVP 1B**; promoted **AI Assistant (Read-Only Policy Q&A + RBAC Tool-Calling Search)** & **Conversational Analytics (NL → Validated Filter JSON)** on **AWS Bedrock `ap-south-1`** to **Version 2 (Scale Plan)** (zero autonomous financial writes, zero raw SQL, PII-masked). Explicitly rejected LMS in MVP, inline editing on financial/statutory fields, and 16-item top-level sidebar clutter. |

---

## 3. Executive Traceability Summary *(See [13_Independent_Blueprint_Audit_Report.md](13_Independent_Blueprint_Audit_Report.md) for the full Requirement-by-Requirement RTM)*

| Business Objective | Decisions | PRD Req IDs | Core DB Tables | Backlog Stories | Verification / Test Gate |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **BO-01** (<24h Onboarding) | `D-001`, `D-008`, `D-009`, `D-022` | `REQ-PLT-001`, `REQ-EMP-003`, `REQ-ONB-001..004` | `tenants`, `pre_joiners`, `employees`, `onboarding_tasks`, `employee_assets` | `ST-104`, `ST-303..305` | Playwright E2E Onboarding + 1,000-row Excel Import perf test |
| **BO-02** (99.9%+ Payroll Accuracy) | `D-002`, `D-013`, `D-014`, `D-023` | `REQ-PAY-001..007`, `REQ-PLT-005` | `statutory_rule_versions`, `pay_groups`, `payroll_ytd_imports`, `payroll_runs`, `payroll_items`, `payroll_item_lines`, `payroll_holds`, `disbursement_batches` | `ST-601..606` | 100+ CA Golden Test Pack (₹0.00 variance) + Dry-Run & 2-Stage Lock tests |
| **BO-03** (≥85% ESS Adoption) | `D-010`, `D-012`, `D-015`, `D-017`, `D-025` | `REQ-ATT-001..007`, `REQ-LVE-001..004`, `REQ-ESS-001..005`, `REQ-EXP-001..004` | `attendance_punches`, `attendance_daily`, `leave_ledger`, `leave_balances`, `leave_requests`, `approval_instances`, `expense_claims`, `hr_queries` | `ST-401..405`, `ST-501..503`, `ST-701..703` | 375px Mobile PWA E2E + 500 RPS Direct-to-S3 punch burst + `leave_ledger` concurrency test |
| **BO-04** (SaaS Monetization) | `D-003`, `D-004`, `D-016`, `D-019`, `D-026` | `REQ-PLT-002..003`, `REQ-ORG-001`, `REQ-PMS-001..003`, `REQ-RPT-001..003` | `subscription_plans`, `subscriptions`, `legal_entities` | `ST-104`, `ST-201`, `ST-705`, `ST-801..805` | Razorpay webhook idempotency & Active+Paid seat metering tests |
| **BO-05** (Security & DPDP) | `D-006`, `D-007`, `D-021`, `D-024`, `D-026` | `REQ-PLT-004`, `REQ-PLT-006`, `REQ-ORG-005`, `REQ-CAP-003`, `NFR-SEC-001..007`, `NFR-PRV-001..005` | `identities`, `tenant_memberships`, `roles`, `user_role_assignments`, `employee_sensitive_data`, `support_access_grants`, `audit_logs` | `ST-102`, `ST-103`, `ST-105`, `ST-203` | Fail-Closed `FORCE RLS` Penetration Suite + Tuple RBAC + `auth_version` <1s Revocation |

---

## 4. Assumptions Requiring Ongoing Governance / Approval
1. **CA Sign-Off Before Go-Live:** All initial Indian statutory rule packs (EPF, ESI, State PT, State LWF, Old/New Regime TDS) loaded into `statutory_rule_versions` must be reviewed and signed off by a qualified Indian Chartered Accountant prior to commercial launch.
2. **No Physical Biometric Hardware in MVP (`D-010`):** Biometric integration in MVP is validated via CSV import and REST Push API payloads; real-time hardware sync agent development begins in Version 2 once test hardware/emulators are procured.
3. **DPDP Legal Privacy Notice Review:** Legal counsel should review the exact consent wording displayed in the Pre-Joiner and Employee ESS onboarding screens prior to production launch.
