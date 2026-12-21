# Deliverable 13: Independent Pre-Build Blueprint Audit Report & RTM

**Audit Type:** Independent Pre-Build CTO / Enterprise Architecture & Requirements Audit  
**Scope:** All 13 blueprint deliverables in `docs/` (`00` through `12`)  
**Audit Date:** December 2026  

---

## 1. Executive Verdict

> [!CAUTION]
> **PRODUCTION READINESS VERDICT: NOT READY (PRE-BUILD BLUEPRINT STAGE — 0% APPLICATION CODE IMPLEMENTED)**
> - **Code & Runtime Status:** Zero source code, APIs, database migrations, automated tests, or Terraform configs exist in the workspace. Every functional requirement's implementation status is strictly **`Not Implemented`**.
> - **Blueprint Quality Status (Pre-Remediation):** **CONDITIONAL PASS PENDING REMEDIATION.** The v2.0 architecture and domain decisions are strong, but our line-by-line audit uncovered **10 concrete defects** (cross-document contradictions introduced during the v1→v2 upgrade, stale ERD/tables, unverified statutory claims not tagged for CA sign-off, and incomplete test/backlog alignment).

---

## 2. Independent Defect Register (`DEF-001` – `DEF-010`)

| Defect ID | Severity | Area | Evidence (File & Lines) | Finding | Remediation Action |
| :---: | :---: | :--- | :--- | :--- | :--- |
| **`DEF-001`** | **Critical** | Implementation | Workspace root (`Get-ChildItem`) | Only 13 Markdown docs exist; zero backend, frontend, DB migration, or test code exists. | Tracked cleanly as `Not Implemented` in RTM; begin Sprint 1 (`EP-01`) only after `DEF-002`–`DEF-010` are closed. |
| **`DEF-002`** | **High** | BRD Sync | `02_Business_Requirements_Document.md` (L4, L16, L53–66, L72, L75) | BRD remained at v1.0: still shows monolithic MVP (missing 1A/1B split), references "payroll reopen" instead of 2-Stage Lock, and omits `identities`/`FORCE RLS` & Tenant Data Takeout. | Upgrade `02_Business_Requirements_Document.md` to v2.0 aligned with `D-022`–`D-026`. |
| **`DEF-003`** | **High** | DB Schema & ERD | `06_Database_Design.md` (L13–38, L71) | Mermaid ERD still renders removed `USERS` entity and omits `IDENTITIES`, `TENANT_MEMBERSHIPS`, `APPROVAL_INSTANCES`, `LEAVE_LEDGER`, `PAY_GROUPS`, `PAYROLL_ITEM_LINES`, `PAYROLL_YTD_IMPORTS`, `PAYROLL_HOLDS`, `DISBURSEMENT_BATCHES`. `employees` still lists `user_id` FK instead of `membership_id`. | Update Mermaid ERD and change `employees.user_id` → `membership_id` referencing `(tenant_id, id)` on `tenant_memberships`. |
| **`DEF-004`** | **High** | RBAC Matrix | `04_User_Roles_and_Permission_Matrix.md` (L42) | Permission matrix table cell for `Company Owner` on Payroll still reads `E (reopen)`, contradicting Governance Rule 2 (2-Stage Lock: pre-disbursement unlock only; finalized runs immutable). | Change cell to `V,A,X,E (pre-disburse unlock)` to match Governance Rule 2. |
| **`DEF-005`** | **High** | PRD Sync & Geocoding Gap | `03_Product_Requirements_Document.md` (L17–18, L39–42, L60–66, L108–110, L115, L128–131, L159, L173–177, L242–247) | Mixed generic `MVP` vs. explicit `MVP 1A`/`MVP 1B` tags; `REQ-PLT-002` ("active employees") contradicts `REQ-PLT-003` ("active + paid-in-month"); `US-PAY-01` AC still says "authorized Reopen"; `US-ATT-01` mentions "reverse-geocoded address" with no geocoding provider specified in Architecture. | Standardize every PRD row to `MVP 1A` or `MVP 1B`, align `REQ-PLT-002` & `US-PAY-01`, and remove undocumented reverse-geocoding dependency from MVP 1A (store raw lat/lng + branch geofence match; optional map/geocoding in V2). |
| **`DEF-006`** | **High** | Unverified Statutory Rules | `03_PRD` (L152), `08_UI_UX` (L84), `10_Testing` (L26–30) | Specific Indian statutory figures/rounding rules (`₹15,000` ceiling, `ESI round-up`, `TDS u/s 288B nearest ₹10`, `Apr–Sep/Oct–Mar`) are stated as fact without explicit **[CA Validation Required]** governance tags, violating *"Do not invent/hardcode statutory rules"*. | Replace hardcoded microcopy with dynamic rule-engine references and tag all statutory examples/test parameters explicitly as **[Example Only — Pending CA Verification Against Current Law]**. |
| **`DEF-007`** | **High** | Testing Strategy Sync | `10_Testing_Strategy.md` (L1–56) | Missing automated test requirements for v2.0 controls: Mid-year YTD migration, Salary Hold/Off-Cycle release, Mid-month Pay Group transfers, Dry-Run side-effect isolation, 2-Stage Lock, `leave_ledger` concurrent `FOR UPDATE`, Tuple RBAC scope-leak, `auth_version` <1s revocation, `FORCE RLS` fail-closed, and Alembic CI migration linter. | Upgrade `10_Testing_Strategy.md` to v2.0 covering all hardened controls. |
| **`DEF-008`** | **Medium** | Index & RTM Sync | `00_README_and_Decision_Log.md` (L27, L60–68) | Heading still says `(`D-001` – `D-021`)` despite listing `D-022`–`D-026`; RTM still references removed `users` table and tracks only 5 high-level objectives instead of linking to the full requirement-level RTM. | Fix heading to `D-001`–`D-026`, update DB table names, and link Deliverable 13's full requirement-level RTM. |
| **`DEF-009`** | **Medium** | Backlog Sync | `12_Development_Backlog.md` (Epics 3, 4, 5, 7) | Remaining stories still use generic `P0`/`P1` instead of `P0 (1A)`/`P1 (1B)`; `ST-401` omits Direct-to-S3 selfie PUT and Offline IndexedDB queue; `ST-402` omits idempotent deduplication. | Align all backlog story priorities to `P0 (1A)` / `P1 (1B)` / `P2` and sync acceptance criteria with v2.0 specs. |
| **`DEF-010`** | **Medium** | Pre-Sprint Artifacts | Architecture / DB | No formal OpenAPI endpoint catalog or column-level SQL Data Dictionary exists yet. | Gate Sprint 1 kickoff on generating OpenAPI stubs (`FastAPI`) and Alembic baseline migration schema reviewed against `06_Database_Design.md`. |

---

## 3. Audit Area 1: Requirement-by-Requirement Traceability Matrix (RTM)

*Per audit rules, every requirement's implementation status is honestly marked **`Not Implemented`** because zero application code exists yet. The `Evidence` and `Defect ID` columns record the exact blueprint verification findings.*

| Requirement ID | Requirement | Expected Behavior | Actual Behavior | Evidence | Status | Defect ID | Recommendation |
| :--- | :--- | :--- | :--- | :--- | :---: | :---: | :--- |
| `REQ-PLT-001` | Self-serve tenant signup & Day-1 setup wizard | Provision isolated tenant in <60s with 4-step Day-1 Setup Checklist | No code exists; spec consistent across PRD/UI/Backlog | `03_PRD` L17; `08_UI_UX` §3.4 | **Not Implemented** | `DEF-001`, `DEF-005` | Tag `MVP 1A`; build in `ST-104`. |
| `REQ-PLT-002` | 3-tier subscription plans & GST billing | Base fee (≤25 seats) + PEPM on active+paid seats, Razorpay GST invoice | No code; PRD L18 says "active" vs. L19 "active+paid" | `03_PRD` L18–19 | **Not Implemented** | `DEF-001`, `DEF-005` | Align L18 to "unique active + paid-in-month". |
| `REQ-PLT-003` | Plan feature gating & Active+Paid seat metering | Prorated billing on unique active + paid-in-month employees | No code; spec complete in PRD & DB | `03_PRD` L19; `06_DB` L50 | **Not Implemented** | `DEF-001` | Build in `ST-104`. |
| `REQ-PLT-004` | Consent-based time-bound Support Access | Zero default Super Admin access; 4h/24h Owner grant + audit log | No code; spec complete across PRD/RBAC/DB | `03_PRD` L20; `04_RBAC` L72 | **Not Implemented** | `DEF-001` | Build in `ST-105`. |
| `REQ-PLT-005` | Versioned Statutory Compliance Rule Packs | Centrally versioned, CA-validated, effective-dated rules + rounding | No code; spec complete in PRD/DB | `03_PRD` L21; `06_DB` L53 | **Not Implemented** | `DEF-001`, `DEF-006` | Require CA validation before production pack publish. |
| `REQ-PLT-006` | 1-Click Tenant Data Takeout Export | Async ZIP of employee CSVs, payroll registers, Form 16s & docs | No code; BRD v1.0 omitted this | `03_PRD` L22; `02_BRD` L55 | **Not Implemented** | `DEF-001`, `DEF-002` | Sync BRD; build in `ST-105` (MVP 1B). |
| `REQ-PLT-007` | Dedicated single-tenant DB option | Enterprise isolated DB provisioning (V2) | Out of MVP scope; spec clear | `03_PRD` L23; `11_Roadmap` | **Not Implemented** | `DEF-001` | Defer to V2/V3 per roadmap. |
| `REQ-ORG-001` | Multi-entity DB with single-entity UI default | `Tenant → Legal Entity` DB; toggleable multi-entity on Growth/Scale | No code; PRD phase tag generic `MVP` | `03_PRD` L39; `06_DB` L57 | **Not Implemented** | `DEF-001`, `DEF-005` | Tag `MVP 1A`; build in `ST-201`. |
| `REQ-ORG-002` | Branches mapped to State/Country, GPS & IP | Drives state PT/LWF/Holidays, geofence & IP whitelist | No code; PRD phase tag generic `MVP` | `03_PRD` L40; `06_DB` L58 | **Not Implemented** | `DEF-001`, `DEF-005` | Tag `MVP 1A`; build in `ST-202`. |
| `REQ-ORG-003` | Departments, Designations, Employment Types, Manager | Hierarchy with cycle prevention & delete guards | No code; PRD phase tag generic `MVP` | `03_PRD` L41; `06_DB` L59–60 | **Not Implemented** | `DEF-001`, `DEF-005` | Tag `MVP 1A`; build in `ST-202`. |
| `REQ-ORG-004` | Optional Org Toggles (Grades, Cost Centers, Dotted-line) | Hidden by default; toggleable in Org Settings | No code; PRD phase tag generic `MVP` | `03_PRD` L42; `06_DB` L61 | **Not Implemented** | `DEF-001`, `DEF-005` | Tag `MVP 1A`; build in `ST-202`. |
| `REQ-ORG-005` | 11 RBAC Templates, Tuple Scope, No-Escalation & Builder | 11 fixed templates (1A), tuple `(perm, scope)` eval, Builder UI (1B) | No code; RBAC L42 has stale `reopen` label | `03_PRD` L43; `04_RBAC` L42 | **Not Implemented** | `DEF-001`, `DEF-004` | Fix `04_RBAC` L42; build in `ST-203`. |
| `REQ-EMP-001` | Complete Employee Master & KMS Sensitive Data | Profile, nominees, bank/PAN encrypted, masked Aadhaar | No code; `06_DB` L71 still has `user_id` FK | `03_PRD` L60; `06_DB` L71–72 | **Not Implemented** | `DEF-001`, `DEF-003`, `DEF-005` | Fix `06_DB` FK to `membership_id`; tag `MVP 1A`. |
| `REQ-EMP-002` | Configurable Auto-Employee ID Series | Prefix series per entity/type + manual override | No code; PRD phase tag generic `MVP` | `03_PRD` L61; `12_Backlog` `ST-301` | **Not Implemented** | `DEF-001`, `DEF-005`, `DEF-009` | Tag `MVP 1A`; build in `ST-301`. |
| `REQ-EMP-003` | Bulk Excel Import Wizard | Template, async validation preview, duplicate detection | No code; PRD phase tag generic `MVP` | `03_PRD` L62; `12_Backlog` `ST-303` | **Not Implemented** | `DEF-001`, `DEF-005`, `DEF-009` | Tag `MVP 1A`; build in `ST-303`. |
| `REQ-EMP-004` | Effective-Dated Job & Compensation History | Non-overlapping timelines incl. `pay_group_id` | No code; PRD phase tag generic `MVP` | `03_PRD` L63; `06_DB` L74–75 | **Not Implemented** | `DEF-001`, `DEF-005`, `DEF-009` | Tag `MVP 1A`; build in `ST-302`. |
| `REQ-EMP-005` | Probation Management & Contract Expiry Alerts | Automated 30/15/7d reminders, confirm/extend actions | No code; PRD phase tag generic `MVP` | `03_PRD` L64; `12_Backlog` `ST-305` | **Not Implemented** | `DEF-001`, `DEF-005`, `DEF-009` | Tag `MVP 1A`; build in `ST-305`. |
| `REQ-EMP-006` | Document Vault, Expiry Alerts & HR Letters | S3 KMS vault (`kyc` vs `tax_proofs`), expiry alerts, letter templates | No code; PRD phase tag generic `MVP` | `03_PRD` L65; `04_RBAC` L63–64 | **Not Implemented** | `DEF-001`, `DEF-005`, `DEF-009` | Tag `MVP 1A`; build in `ST-305`. |
| `REQ-EMP-007` | Appraisal & Promotion History Tab | Manual log in MVP; auto-linked in V2 PMS | No code; PRD phase tag generic `MVP` | `03_PRD` L66 | **Not Implemented** | `DEF-001`, `DEF-005` | Tag `MVP 1A`; include in `ST-302`. |
| `REQ-EMP-008` | E-Signature & BGV Integrations | V2 integrations | Out of MVP scope | `03_PRD` L67 | **Not Implemented** | `DEF-001` | Defer to V2. |
| `REQ-ONB-001..004` | Pre-Joiner KYC Portal, Convert, Checklists, Assets | Digital onboarding & asset register in MVP 1B | No code; BRD v1.0 still lists under MVP 1 | `03_PRD` L83–86; `02_BRD` L58 | **Not Implemented** | `DEF-001`, `DEF-002`, `DEF-009` | Sync BRD & Backlog to `MVP 1B`. |
| `REQ-REC-001..002` | Recruitment & ATS | Requisitions, Careers Page, Pipeline, Interviews, Offers | Out of MVP scope (V2) | `03_PRD` L87–88 | **Not Implemented** | `DEF-001` | Defer to V2 (`ST-801`). |
| `REQ-ATT-001` | Web + PWA GPS/Geo-Fence/Selfie/Offline Attendance | Direct-to-S3 selfie, IndexedDB offline queue + >5m drift review | No code; `US-ATT-01` L115 cites unspecified reverse-geocoding | `03_PRD` L104, L115; `07_Arch` L60 | **Not Implemented** | `DEF-001`, `DEF-005`, `DEF-009` | Remove reverse-geocoding from MVP 1A; sync `ST-401`. |
| `REQ-ATT-002` | Biometric CSV Import & Idempotent REST Push API | Unique deduplication on `(tenant, emp, time, source)` | No code; `ST-402` omits deduplication AC | `03_PRD` L105; `12_Backlog` `ST-402` | **Not Implemented** | `DEF-001`, `DEF-009` | Update `ST-402` AC & tag `P0 (1A)`. |
| `REQ-ATT-003` | Fixed & Night Shifts (1A); Rotational Rosters (1B) | Cross-midnight attribution; bulk rosters in 1B | No code; BRD v1.0 lists all in MVP 1 | `03_PRD` L106; `02_BRD` L59 | **Not Implemented** | `DEF-001`, `DEF-002`, `DEF-009` | Sync BRD & `ST-403` to `1A`/`1B`. |
| `REQ-ATT-004..007` | Policy Cascade, Punch-Pairing, OT, Regularization, Lock | Precedence cascade, `first_last`/`paired_hours`, OT, cutoff lock | No code; L108–110 tagged generic `MVP` | `03_PRD` L107–110 | **Not Implemented** | `DEF-001`, `DEF-005`, `DEF-009` | Tag `MVP 1A`; sync `ST-404..405`. |
| `REQ-ATT-008..009` | Native Mobile Apps, Biometric Agent (V2); Auto-Shift (V3) | Deferred post-MVP | Out of MVP scope | `03_PRD` L111–112 | **Not Implemented** | `DEF-001` | Defer to V2/V3. |
| `REQ-LVE-001..004` | Full Leave Engine + Append-Only `leave_ledger` | Indian templates, pro-rata accruals, sandwich, `FOR UPDATE` ledger | No code; PRD L128–131 generic `MVP`; `10_Testing` lacks concurrency test | `03_PRD` L128–131; `06_DB` L90 | **Not Implemented** | `DEF-001`, `DEF-005`, `DEF-007` | Tag `MVP 1A`; add ledger concurrency test to `10_Testing`. |
| `REQ-LVE-005` | Staffing-Conflict Leave Guardrails | V2 enhancement | Out of MVP scope | `03_PRD` L132 | **Not Implemented** | `DEF-001` | Defer to V2. |
| `REQ-PAY-001..004` | Pay Groups, YTD/12B, Holds, Dry-Run, 2-Stage Lock, Encrypted PDFs | Normalized `payroll_item_lines`, off-cycle hold release, chunked AES PDFs | No code; `US-PAY-01` L159 & `02_BRD` L75 still reference "Reopen" | `03_PRD` L148–151, L159; `02_BRD` L75 | **Not Implemented** | `DEF-001`, `DEF-002`, `DEF-005`, `DEF-007` | Fix `US-PAY-01` & `BR-04`; add v2.0 tests to `10_Testing`. |
| `REQ-PAY-005` | Effective-Dated India Statutory Engine + Rounding | Zero hardcoded rates; CA-validated versioned rule packs | No code; L152 cites specific rounding rules without CA-validation tag | `03_PRD` L152; `10_Testing` L26–30 | **Not Implemented** | `DEF-001`, `DEF-006` | Tag all statutory examples as pending CA validation. |
| `REQ-PAY-006..007` | ESS Tax Portal (1A) & ECR/ESI (1A) / 24Q & Form 16 (1B) | Regime/ITD/POI (`tax_proofs`), upload-ready compliance files | No code; BRD v1.0 lumps 24Q/16 into MVP 1 | `03_PRD` L153–154; `02_BRD` L61 | **Not Implemented** | `DEF-001`, `DEF-002` | Sync BRD to `1A`/`1B`. |
| `REQ-PAY-008..009` | Direct Bank-API & Tally (V2); Global Packs (V3) | Deferred post-MVP | Out of MVP scope | `03_PRD` L155–156 | **Not Implemented** | `DEF-001` | Defer to V2/V3. |
| `REQ-ESS-001..005` | Core ESS Portal, Profile Updates, Policies, HR Queries | 375px PWA + desktop hub, approval-gated edits, read-ack, tickets | No code; L173–177 tagged generic `MVP` | `03_PRD` L173–177; `08_UI_UX` §3.3 | **Not Implemented** | `DEF-001`, `DEF-005`, `DEF-009` | Tag `MVP 1A`; sync `ST-701..702`. |
| `REQ-ESS-006` | SLA Multi-Department Helpdesk | V2 enhancement | Out of MVP scope | `03_PRD` L178 | **Not Implemented** | `DEF-001` | Defer to V2. |
| `REQ-EXP-001..004` | Payroll-Linked Expense & Reimbursement (MVP 1B) | Categories, caps, receipts, Manager→Finance, Payroll/off-cycle | No code; BRD v1.0 & `ST-703` still list under MVP 1 / `P0` | `03_PRD` L192–195; `02_BRD` L63; `12_Backlog` | **Not Implemented** | `DEF-001`, `DEF-002`, `DEF-009` | Sync BRD & `ST-703` to `MVP 1B` / `P1 (1B)`. |
| `REQ-EXP-005` | Receipt OCR, Mileage/Per-Diem, Multi-Currency | V2 enhancement | Out of MVP scope | `03_PRD` L196 | **Not Implemented** | `DEF-001` | Defer to V2. |
| `REQ-EXT-001..005` | Exit Management (HR Separation & F&F in 1A; ESS/Clearances/Letters in 1B) | Notice buyout, parallel clearances, asset recovery, LWD `auth_version` revoke | No code; BRD v1.0 & `ST-704` still list as monolithic MVP | `03_PRD` L210–214; `02_BRD` L64; `12_Backlog` | **Not Implemented** | `DEF-001`, `DEF-002`, `DEF-009` | Sync BRD & `ST-704` to `1A`/`1B`. |
| `REQ-EXT-006` | Exit Interview Analytics & Alumni Portal | V2 enhancement | Out of MVP scope | `03_PRD` L215 | **Not Implemented** | `DEF-001` | Defer to V2. |
| `REQ-PMS-001..004` | Performance Management (KPIs/Reviews V2; 360°/PIPs V3) | Deferred post-MVP | Out of MVP scope | `03_PRD` L229–232 | **Not Implemented** | `DEF-001` | Defer to V2/V3. |
| `REQ-RPT-001..002` | Role Dashboards & 25+ Standard Reports | RBAC-scoped Excel/CSV/PDF exports with universal filters | No code; L242–243 generic `MVP` | `03_PRD` L242–243 | **Not Implemented** | `DEF-001`, `DEF-005`, `DEF-009` | Tag `MVP 1A` (core) / `1B` (expense/exit reports). |
| `REQ-RPT-003` | Custom Report Builder & Scheduled Emails | V2 enhancement | Out of MVP scope | `03_PRD` L244 | **Not Implemented** | `DEF-001` | Defer to V2. |
| `REQ-CAP-001..003` | Runtime Approvals (1A) / Workflow Builder (1B), Notifications, Search & Audit | `approval_instances`, In-App/SES, `Ctrl+K`, append-only `audit_logs` | No code; L246–247 generic `MVP` | `03_PRD` L245–247 | **Not Implemented** | `DEF-001`, `DEF-005`, `DEF-009` | Tag `MVP 1A` / `1B`; sync `ST-705..706`. |
| `REQ-CAP-004..005` | SMS/WhatsApp, Public APIs/Webhooks (V2); Multi-Language (V3) | Deferred post-MVP | Out of MVP scope | `03_PRD` L248–249 | **Not Implemented** | `DEF-001` | Defer to V2/V3. |

---

## 4. Audit Area 2: Technology Stack & Design Assessment (Pre-Build)

| Dimension | Selected Choice | Audit Assessment | Risk / Watch-Out |
| :--- | :--- | :---: | :--- |
| **Backend** | Python 3.12+ / FastAPI (Modular Monolith) + SQLAlchemy 2.0 Async + Celery | **Strong** | Strictly use `Decimal` (never `float`) for all currency/payroll math; enforce clean module import boundaries (e.g., `import-linter` in CI) so the modular monolith doesn't degrade into spaghetti. |
| **Frontend** | Next.js (App Router) + React + TypeScript + Tailwind CSS (PWA) | **Strong** | Share OpenAPI-generated TypeScript types (`openapi-typescript`) from FastAPI so frontend/backend contracts never drift. |
| **Database** | PostgreSQL 16 + PgBouncer (`transaction` mode) + `FORCE RLS` | **Strong** | Ensure Alembic migrations run as an isolated privileged migration role while the runtime app uses a restricted non-owner role so `FORCE RLS` can never be bypassed. |
| **Infrastructure** | AWS `ap-south-1` (ECS Fargate, RDS Multi-AZ, ElastiCache, S3, CloudFront, WAF) | **Strong** | Pin all container images to immutable digests; configure RDS Proxy or PgBouncer sizing before 500 RPS load tests. |

---

## 5. Remediation Verification Status
- **`DEF-002` through `DEF-009`:** **CLOSED & VERIFIED** across `00`, `02`, `03`, `04`, `06`, `08`, `09`, `10`, and `12` (confirmed via automated cross-document sweep).
- **`DEF-010` (OpenAPI Stubs & SQL Data Dictionary):** Scheduled as Sprint 1 Day-1 pre-coding deliverable alongside Alembic baseline schema.
- **`DEF-001` (Application Implementation):** Open — ready to begin **Sprint 1 (`EP-01`: Platform Foundation, Global Identities, `FORCE RLS`, FastAPI + Next.js Scaffolding)**.
