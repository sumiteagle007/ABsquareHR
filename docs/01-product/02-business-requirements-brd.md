# Deliverable 2: Business Requirements Document (BRD)

**Product:** ABsquareHR — Multi-Tenant SaaS HRMS  
**Version:** 2.0 *(Hardened & Audit-Aligned Baseline — Staged MVP 1A / 1B)*  
**Target Market:** India SMEs (25–250 employees primary; 10–1,000+ supported)  

---

## 1. Executive Summary & Business Objectives
ABsquareHR is a commercial B2B SaaS HRMS engineered to automate employee lifecycle management, attendance, leave, expenses, exit settlements, and India-compliant monthly payroll for SMEs.

### Measurable Business Objectives
| ID | Objective | Target Success Metric (12 Months Post-Launch) |
| :--- | :--- | :--- |
| **BO-01** | Rapid Self-Serve Onboarding | ≥80% of 10–100 employee tenants go live within 24 hours without engineering support. |
| **BO-02** | Payroll Accuracy & Trust | 99.9%+ accuracy across statutory calculations (EPF, ESI, PT, LWF, TDS) verified against CA test packs; <1% pre-disbursement unlock rate due to system errors. |
| **BO-03** | Employee Self-Service Adoption | ≥85% monthly active employee rate on ESS web/PWA for attendance, leave, and payslips. |
| **BO-04** | Commercial SaaS Monetization | 3-tier subscription model (Starter / Growth / Scale) with Base Fee (up to 25 employees) + PEPM, automated GST invoicing, and ≥110% net revenue retention via Growth→Scale upgrades. |
| **BO-05** | Multi-Tenant Security & Privacy | Zero cross-tenant data leakage; 100% audit coverage on payroll, RBAC, and consent-based support access; full alignment with India's DPDP Act. |

---

## 2. Stakeholder Analysis

| Stakeholder | Category | Primary Goals | Key Pain Points Today |
| :--- | :--- | :--- | :--- |
| **Platform Super Admin** | SaaS Operator | Onboard tenants, manage billing/plans, publish validated statutory updates, monitor platform health. | Manual tenant provisioning; risky support access to live customer data. |
| **Company Owner / MD** | Buyer / Approver | Predictable payroll cost, zero statutory penalties, headcount/attrition visibility, affordable pricing. | Spreadsheet errors, delayed compliance filings, opaque HR software pricing. |
| **Company Admin** | Configurator | Set up org structure, branches, roles, approval workflows, and billing without IT help. | Complex enterprise tools requiring weeks of consultant setup. |
| **HR Head / HR Executive** | Core Operator | Fast onboarding, accurate attendance/leave tracking, policy enforcement, clean exits, fewer routine queries. | Chasing employees on WhatsApp/email for KYC docs, attendance fixes, and leave balances. |
| **Payroll Administrator** | Core Operator | Fast, error-free monthly pay runs, automated LOP/arrears/F&F, upload-ready ECR/ESI/24Q files. | Reconciling attendance sheets manually every month; statutory threshold changes. |
| **Finance Manager** | Checker / Verifier | Maker-Checker payroll review, month-over-month variance checks, expense receipt verification, cost-center summaries. | No clear audit trail of salary changes or ad-hoc deductions before bank transfer. |
| **Dept Head / Manager / Team Leader** | People Manager | Quick mobile/web approvals for leave, attendance regularization, overtime, and expenses; team availability view. | Approval bottlenecks and lack of visibility into who is off or late. |
| **Employee** | End User | Easy punch-in/out, transparent leave balances, instant payslips, simple tax & expense submissions. | Waiting on HR for payslips, Form 16, or leave status updates. |

---

## 3. Core Business Processes Covered

1. **Tenant Subscription & Setup:** Self-serve signup → Plan selection (Starter/Growth/Scale) → Company & Branch setup → Policy defaults applied → Bulk Excel Employee Import → Go-Live.
2. **Hire-to-Onboard:** Pre-Joiner created → Self-service KYC/bank upload → Verification → Convert to Employee (auto-ID) → Onboarding checklists & Asset allocation → Probation tracking.
3. **Time-to-Attendance:** Daily Web/Mobile PWA punch (GPS/Geo-Fence/Selfie/WFH/Field) or Biometric CSV/API import → Shift & grace/penalty evaluation → Overtime & Missing-punch regularization → Payroll cutoff lock.
4. **Leave Lifecycle:** Policy accrual (upfront/pro-rata) → ESS leave request → Sandwich/holiday/balance validation → Multi-level approval → Cancellation/encashment → LWP feed to Payroll.
5. **Expense-to-Reimbursement:** ESS claim with receipt → Policy cap check → Manager approval → Finance verification → Payout via Payroll or off-cycle bank transfer.
6. **Attendance-to-Payroll & Compliance:** Cutoff lock → Auto-pull LOP, OT, arrears, loans, approved expenses, F&F → Statutory calculation (effective-dated EPF/ESI/PT/LWF/TDS) → MoM variance review → Maker-Checker approval → Lock → Payslips, Bank files & Statutory returns (ECR, ESI, PT, LWF, 24Q, Form 16).
7. **Resign-to-Exit (Offboarding):** ESS resignation / HR separation → Notice period & buyout calculation → Department clearances & Asset recovery → Final attendance & Leave encashment → F&F Settlement → Relieving/Experience letters & Access revocation.
8. **Talent Growth (Version 2+):** Recruitment/ATS (Requisitions → Candidates → Interviews → Offers) & Performance Management (KPIs → Reviews → Ratings → Increments).

---

## 4. Functional Scope Summary (MoSCoW Phasing — Staged MVP 1A / 1B)

| Module / Capability | MVP 1A (Months 1–4.5) | MVP 1B (Months 5–7) | Version 2 & 3 |
| :--- | :--- | :--- | :--- |
| **Platform & Multi-Tenancy** | Global `identities` + `tenant_memberships`, `FORCE RLS`, Starter/Growth/Scale billing (active+paid seats) + GST, Multi-Entity DB (single-entity UI default), Consent-based Support Access | 1-Click Tenant Data Takeout Export (DPDP portability) | Dedicated DB option, SSO (Google/Entra/SAML), Public APIs & Webhooks (V2); Multi-language UI (V3) |
| **Org & RBAC** | Branches, Depts, Designations, Managers, Optional Grades/Cost Centers/Dotted-line, 11 Fixed Role Templates (tuple `(perm, scope)` eval, no-privilege-escalation), Runtime `approval_instances` (1–2 level) | Custom Role Builder UI, Conditional Workflow Builder UI + OOO Delegation, Custom Fields Admin UI | Advanced ABAC rules (V3) |
| **Employee Master & Onboarding** | Effective-dated Profile, Job (`pay_group_id`) & Comp History, Auto-ID, Bulk Excel Import, Day-1 Setup Checklist, Probation/Contract Alerts, Document Vault (`kyc`/`tax_proofs`) + Expiry Alerts, HR Letters | Pre-Joiner Self-Service KYC Portal, Convert to Employee, Onboarding Checklists, Asset Allocation Register | Full Recruitment/ATS, E-Signature & BGV Integrations (V2) |
| **Attendance & Shifts** | Web (IP whitelist), Mobile PWA (GPS, Geo-Fence, Direct-to-S3 Selfie, WFH, Field, Offline IndexedDB Queue), Biometric CSV/Idempotent API, Fixed & Night shifts, Punch-Pairing, Grace/Penalties, OT, Regularization | Bulk Rotational Shift Rosters | Native iOS/Android Apps, Real-Time Biometric Sync Agent (V2); Auto-Shift Detection (V3) |
| **Leave Management** | Full Leave Engine (Indian defaults + custom), Append-Only `leave_ledger` (`FOR UPDATE`), Pro-rata accruals, Carry-forward/Encashment, Sandwich rules, Team Calendar | — | Automated Staffing-Conflict Guardrails (V2) |
| **Payroll & India Statutory** | Pay Groups, Formula AST structures, Mid-Year YTD/Form 12B Migration, Ad-Hoc Inputs, LOP, Pro-rata, Auto-Arrears, Loans, F&F, Salary Holds + Off-Cycle Release, Sandbox Dry-Run, 2-Stage Lock, Normalized `payroll_item_lines`, Effective-dated EPF/ESI/PT/LWF/TDS/Gratuity, ESS Tax Portal, Chunked AES-256 PDF Payslips, Bank files, EPF ECR & ESI/PT/LWF | Quarterly Form 24Q Export & Annual Form 16 Part B (+ Part A merge) | Direct Bank-API Auto-Disbursal & Tally/Zoho Books Live Sync (V2); Multi-country packs (V3) |
| **ESS, Expenses & Exit** | Mobile-First PWA ESS Dashboard, Approval-gated Profile Updates, Announcements, Policies + Read-Ack, Directory/Org Chart, Lightweight HR Queries, HR-Initiated Separation + F&F | Payroll-Linked Expense & Reimbursement, ESS Resignation, Notice Buyout, Parallel Clearances & Asset Recovery, Relieving/Experience Letters | SLA Helpdesk, Receipt OCR, Exit Surveys & Alumni Portal (V2) |
| **Performance & Reports** | Appraisal & Promotion History in Profile, Role-based Dashboards, Core Standard Reports (Excel/CSV/PDF) | Expense & Exit Standard Reports | Goals/KPIs & Reviews, Custom Report Builder & Scheduled Emails, SMS/WhatsApp (V2); 360° & PIPs (V3) |

---

## 5. Key Business Rules

- **BR-01 (Fail-Closed Tenant Isolation):** No user, API request, report, or background job may read or mutate data belonging to another tenant. Enforced via global `identities` + `tenant_memberships`, non-superuser DB role, PostgreSQL **`FORCE ROW LEVEL SECURITY`** (`USING` + `WITH CHECK`), and composite `(tenant_id, id)` foreign keys.
- **BR-02 (Policy Precedence Cascade):** When attendance, shift, or leave policies exist at multiple hierarchy levels, the most specific assignment wins: `Employee > Department > Branch > Legal Entity > Company Default`.
- **BR-03 (No Hardcoded Statutory Rules):** All statutory slabs, ceilings, rounding rules, employer/employee rates, state PT/LWF tables, and income tax rules must be stored as CA-validated, effective-dated records (`effective_from`, `effective_to`, `version`, `validated_by`) so historical payroll recalculations always use the rule active for that pay period.
- **BR-04 (2-Stage Payroll Lock & Maker-Checker):** Approved payroll enters **Stage 1 (`Approved — Pre-Disbursement`)**, unlockable only by `Company Owner` + MFA + mandatory reason. Once bank disbursement/statutory filing is confirmed, it transitions to **Stage 2 (`Disbursed & Finalized`)**—strictly immutable forever; any late attendance/salary corrections flow as next-month **LOP Reversal** or **Arrears**.
- **BR-05 (Sensitive Data Privacy):** Compensation/CTC, bank account numbers, PAN, masked Aadhaar, and payroll runs are strictly hidden from Reporting Managers, Team Leaders, and non-authorized HR Executives unless explicitly granted via RBAC.
- **BR-06 (Consent-Based Support Access):** Platform Super Admins have zero default access to tenant employee/payroll data and may only view a tenant's workspace via a customer-approved, time-bound, revocable Support Access token.
- **BR-07 (Data Residency & DPDP Compliance):** Indian tenant data is stored in AWS Mumbai (`ap-south-1`), with explicit employee consent notices, configurable retention windows, and statutory-compliant erasure/anonymization workflows.

---

## 6. Assumptions & Constraints

### Assumptions *(Validated during Discovery)*
1. **No Physical Biometric Hardware in MVP (`D-010`):** MVP relies on Web/PWA punches plus CSV/API import for biometric punches; real-time hardware agents are scoped to Version 2.
2. **Upload-Ready Statutory Files vs. Direct Govt Filing (`D-014`):** MVP generates verified upload-ready statutory files (EPF ECR, ESI, Form 24Q, Form 16 Part B) rather than direct automated API filing with Indian government portals.
3. **CA/Legal Sign-Off on Statutory Rule Packs:** Before production launch and after every Union Budget or state PT/LWF notification, a qualified Indian Chartered Accountant (CA) / labor-law advisor must validate the effective-dated compliance rule packs loaded into the Compliance Engine.
4. **English-First UI (`D-020`):** MVP ships in English with i18n keys wired throughout the frontend to support Hindi and international languages in Version 3.

### Constraints
1. **Tech Stack (`D-021`):** Python (FastAPI) backend, React/Next.js (TypeScript + Tailwind CSS) frontend, PostgreSQL (RLS), Redis/Celery workers, AWS S3, hosted on AWS `ap-south-1`.
2. **MVP Discipline:** Recruitment/ATS, Performance Management, Native Mobile Apps, Direct Bank-API disbursal, and Custom Report Builder are intentionally excluded from MVP to protect launch quality and speed.
