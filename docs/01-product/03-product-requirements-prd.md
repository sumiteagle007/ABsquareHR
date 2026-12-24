# Deliverable 3: Product Requirements Document (PRD)

**Product:** ABsquareHR — Multi-Tenant SaaS HRMS  
**Version:** 2.0 *(Hardened Baseline — Staged MVP 1A / 1B)*  
**Requirement ID Convention:** `REQ-<MODULE>-<NNN>`  
**Prioritization:** MoSCoW (`Must (1A)` = Launch Core Months 1–4.5, `Must (1B)` = Fast-Follow Months 5–7, `Should` = V2, `Could` = V3)  

---

## Module 1: Platform Multi-Tenancy, Subscription & Billing (`PLT`)

- **Objective:** Enable independent SME companies to self-subscribe, configure plans, manage billing/GST invoices, and operate in strictly isolated workspaces.
- **Primary Personas:** Platform Super Admin, Company Owner, Company Admin.

| Req ID | Requirement | Priority | Phase |
| :--- | :--- | :---: | :---: |
| `REQ-PLT-001` | Self-serve tenant signup with subdomain/workspace creation, email verification, and guided 15-minute setup wizard. | Must | MVP 1A |
| `REQ-PLT-002` | Subscription plans (**Starter**, **Growth**, **Scale**) with Base Fee (up to 25 unique active + paid-in-month employees) + PEPM beyond 25, monthly/annual billing toggle, and automated GST invoice generation (Razorpay/Stripe). | Must | MVP 1A |
| `REQ-PLT-003` | Feature gating by plan tier and automatic seat metering based on **unique active + paid-in-month employees** (covering mid-month F&F exits accurately, prorated mid-cycle). | Must | MVP 1A |
| `REQ-PLT-004` | Consent-based, time-bound, revocable **Support Access** grant by Company Owner/Admin (4h/24h, Read-Only or Edit) with immutable audit trail visible to tenant. | Must | MVP 1A |
| `REQ-PLT-005` | Centrally managed, versioned **Statutory Compliance Rule Pack** publisher for Platform Super Admin (draft → CA-validated → published with `effective_from` dates & statutory rounding rules). | Must | MVP 1A |
| `REQ-PLT-006` | **1-Click Tenant Data Takeout Export** (DPDP portability): async ZIP export of employee CSVs, payroll registers, Form 16s, and documents upon offboarding/cancellation. | Must | MVP 1B |
| `REQ-PLT-007` | Dedicated single-tenant database provisioning option for 1,000+ enterprise customers. | Should | V2 |

- **User Story (`US-PLT-01`):** *As a Company Owner, I want to sign up, pick the Growth plan, and pay via UPI/card with an automatic GST invoice so my HR team can start onboarding employees today.*
  - **Acceptance Criteria:** Account provisioned within 60 seconds; default Legal Entity, 11 RBAC role templates, and Indian leave/holiday starter templates auto-seeded; GST-compliant PDF invoice emailed upon payment.
- **Dependencies:** Auth/MFA, PostgreSQL RLS, Payment Gateway (Razorpay/Stripe).
- **Exception Scenarios:** Payment failure triggers a 7-day grace banner before transitioning tenant to read-only mode (never auto-deletes data); active employee count exceeding plan cap warns admin before billing prorated seats.

---

## Module 2: Organization Structure & RBAC (`ORG`)

- **Objective:** Model SME org hierarchies cleanly—simple for single-company 25-person teams, scalable to multi-entity 1,000+ employee groups.
- **Primary Personas:** Company Owner, Company Admin, HR Head.

| Req ID | Requirement | Priority | Phase |
| :--- | :--- | :---: | :---: |
| `REQ-ORG-001` | Multi-entity data model (`Tenant → Legal Entity`) with single-entity UI by default; Growth/Scale plans can add Legal Entities with distinct PAN, TAN, PF, ESI, PT, and LWF registrations. | Must | MVP 1A |
| `REQ-ORG-002` | Manage **Branches / Work Locations** mapped to Country & State (driving state-wise PT, LWF, and Holiday Calendars), plus office GPS coordinates & Wi-Fi IP ranges. | Must | MVP 1A |
| `REQ-ORG-003` | Manage **Departments** (with optional Sub-Departments/Teams), **Designations**, **Employment Types** (Full-Time, Part-Time, Contract, Intern, Consultant), and **Primary Reporting Hierarchy**. | Must | MVP 1A |
| `REQ-ORG-004` | Optional Org Settings toggles for **Grades/Bands**, **Cost Centers**, **Secondary/Dotted-Line Manager**, and **Employee Categories** (Office, Field, Shift/Factory). | Must | MVP 1A |
| `REQ-ORG-005` | Pre-configured **11 RBAC role templates + Multi-Role assignment + Data-Level Scoping** in MVP 1A (tuple-based `(permissions, scope)` evaluation & no-privilege-escalation rule); **Custom Role Builder UI** in MVP 1B. | Must | MVP 1A / 1B |

- **User Story (`US-ORG-01`):** *As a Company Admin, I want to create a Branch HR role scoped only to our Pune branch without salary visibility so local HR can manage attendance and documents safely.*
  - **Acceptance Criteria:** Branch HR sees only Pune employees across lists, attendance, leave, and exports; compensation/payroll tabs and APIs return HTTP 403 / hidden UI.
- **Business Rules:** An employee cannot be their own manager; circular reporting chains are rejected; deleting a Branch/Department with active employees is blocked (must reassign first).
- **Dependencies:** Module 1 (`PLT`).
- **Exception Scenarios:** Deactivating a manager with active reportees prompts HR to bulk-reassign reportees to a new manager.

---

## Module 3: Employee Management (`EMP`)

- **Objective:** Maintain a single, effective-dated source of truth for every employee's profile, documents, job history, compensation history, and lifecycle milestones.
- **Primary Personas:** HR Head, HR Executive, Payroll Admin, Employee.

| Req ID | Requirement | Priority | Phase |
| :--- | :--- | :---: | :---: |
| `REQ-EMP-001` | Complete Employee Master: Personal, Contact, Emergency Contacts, Dependents & Nominees (PF/Gratuity/Insurance), Bank Details, Statutory IDs (PAN, masked Aadhaar, UAN, ESIC), Employment Info, and Custom Fields (`custom_fields_jsonb` in 1A; Admin UI in 1B). | Must | MVP 1A |
| `REQ-EMP-002` | Configurable **Auto-Employee ID Series** per Legal Entity or Employment Type (e.g., `EMP-0001`, `CON-001`) with manual override for migrations. | Must | MVP 1A |
| `REQ-EMP-003` | **Bulk Excel Import Wizard** with downloadable template, row-level validation preview, duplicate detection, and partial/full commit report. | Must | MVP 1A |
| `REQ-EMP-004` | Immutable, **Effective-Dated Job History** (transfers, promotions, manager/dept/branch/designation/`pay_group_id` changes) and **Compensation History** (salary revisions with effective dates). | Must | MVP 1A |
| `REQ-EMP-005` | **Probation Management** (automated review reminders at 30/15/7 days prior; Confirm or Extend actions) and **Contract Expiry Alerts**. | Must | MVP 1A |
| `REQ-EMP-006` | **Document Vault** per employee (`emp.documents.kyc` vs. `emp.documents.tax_proofs`) with category tags, verification status, **Document Expiry Alerts**, and company-branded **HR Letter Templates** (Appointment, Confirmation, Increment, Relieving). | Must | MVP 1A |
| `REQ-EMP-007` | Appraisal & Promotion History record tab (manual entry in MVP 1A; auto-populated by PMS in V2). | Must | MVP 1A |
| `REQ-EMP-008` | Native E-Signature (Aadhaar eSign / DocuSign) and Background Verification (BGV) partner integrations. | Should | V2 |

- **User Story (`US-EMP-01`):** *As an HR Head, I want to record a backdated salary revision effective 2 months ago so Payroll automatically calculates arrears in the next pay run.*
  - **Acceptance Criteria:** New compensation record saved with `effective_from` date; prior record auto-closed with `effective_to = effective_from - 1 day`; Payroll Engine detects delta and queues arrears line item.
- **Dependencies:** Module 2 (`ORG`), AWS S3 File Service.
- **Exception Scenarios:** Duplicate PAN/UAN/Email within same Legal Entity flags validation warning/error; overlapping effective dates on compensation records are rejected.

---

## Module 4: Digital Onboarding & Recruitment (`ONB` / `REC`)

- **Objective:** Deliver frictionless Day-1 digital onboarding and asset tracking in MVP, expanding into full Applicant Tracking (ATS) in Version 2.
- **Primary Personas:** HR Executive, HR Head, Hiring Manager, Candidate/Pre-Joiner, IT/Admin.

| Req ID | Requirement | Priority | Phase |
| :--- | :--- | :---: | :---: |
| `REQ-ONB-001` | **Pre-Joiner Portal:** HR creates Pre-Joiner → secure time-limited link emailed → candidate submits personal info, bank details, PAN/Aadhaar, and education/previous employment docs before Day 1. | Must | MVP 1B |
| `REQ-ONB-002` | One-click **"Convert to Employee"** after HR verification: auto-generates Employee ID, provisions ESS login, and carries over verified KYC/bank data. | Must | MVP 1B |
| `REQ-ONB-003` | Configurable **Onboarding Checklists** with task templates assigned to HR, IT, Reporting Manager, and Employee, with due dates and completion tracking. | Must | MVP 1B |
| `REQ-ONB-004` | **Asset Allocation Register:** Track company assets (laptop, phone, ID card, SIM) issued to employees with serial number, condition, issue date, and return status. | Must | MVP 1B |
| `REQ-REC-001` | **Manpower Requisitions & Job Openings** with approval workflow and hosted company Careers Page. | Should | V2 |
| `REQ-REC-002` | **Applicant Tracking (ATS):** Configurable hiring pipeline stages, resume storage, interview scheduling, interviewer feedback scorecards, candidate selection, and **Offer Letter Generation & Acceptance**. | Should | V2 |

- **User Story (`US-ONB-01`):** *As an HR Executive, I want a new hire to upload their KYC and bank details before Day 1 so I can convert them into an active employee in one click without re-typing data.*
  - **Acceptance Criteria:** Pre-joiner link expires after joining or 14 days; HR can reject individual blurred documents with comment for re-upload; conversion creates active Employee Master + triggers onboarding checklist.
- **Dependencies:** Module 3 (`EMP`), Notification Engine.
- **Exception Scenarios:** Candidate backs out ("No-Show") → HR marks Pre-Joiner as *Withdrawn*, revoking portal link and cancelling pending checklist/asset tasks.

---

## Module 5: Attendance & Workforce Management (`ATT`)

- **Objective:** Accurately capture employee work time across desk, remote, field, and shift workforces, applying configurable policies that feed directly into Payroll.
- **Primary Personas:** Employee, Reporting Manager, HR Head, Payroll Admin.

| Req ID | Requirement | Priority | Phase |
| :--- | :--- | :---: | :---: |
| `REQ-ATT-001` | **Web Clock-In/Out** (with optional Office IP whitelist) and **Mobile-Responsive PWA Clock-In/Out** with **GPS coordinates**, configurable **Geo-Fencing**, **Direct-to-S3 Selfie capture**, **WFH tagging**, **Field Check-In/Out**, and **Offline IndexedDB Punch Queue** (iOS Safari safe + >5 min clock-drift manager review flag). | Must | MVP 1A |
| `REQ-ATT-002` | **Biometric Bridge:** Configurable **Excel/CSV punch log upload** + documented **REST Push API** with idempotent `(tenant_id, device_id, emp_code, punch_time_utc)` deduplication. | Must | MVP 1A |
| `REQ-ATT-003` | **Shift Management:** Fixed Day shifts & **Night/Overnight shifts** (cross-midnight attribution) in MVP 1A; **Rotational Shift Rosters** (bulk weekly/monthly assignment) in MVP 1B. | Must | MVP 1A / 1B |
| `REQ-ATT-004` | **Attendance Policy Engine** with precedence cascade (`Employee > Dept > Branch > Company`): configurable **Punch-Pairing Mode** (`First-In/Last-Out` vs. `Total Paired Hours` with odd-punch Missing Punch flagging), grace periods, late/early penalties, Full-Day vs. Half-Day hours, Weekly Off patterns, and Branch Holiday Calendars. | Must | MVP 1A |
| `REQ-ATT-005` | **Overtime (OT) Management:** Eligibility rules, minimum extra-hours threshold, configurable multipliers (`1x / 1.5x / 2x`), manager approval, and settlement mode (**Payroll OT Pay** or **Comp-Off credit**). | Must | MVP 1A |
| `REQ-ATT-006` | **Attendance Regularization & Missing Punch Workflow:** Employee submits correction with reason (configurable monthly cap) → Manager/HR approval → auto-recomputes daily status. | Must | MVP 1A |
| `REQ-ATT-007` | **Attendance Cutoff & Lock:** Monthly attendance summary lock per pay group feeding LOP, Paid Days, and Approved OT hours to Payroll. | Must | MVP 1A |
| `REQ-ATT-008` | Native iOS/Android Mobile Apps & Real-Time Windows/Cloud Biometric Sync Agent (eSSL, ZKTeco, Matrix). | Should | V2 |
| `REQ-ATT-009` | Automated Shift Detection from raw punch times. | Could | V3 |

- **User Story (`US-ATT-01`):** *As a Field Sales Employee, I want to clock in from my mobile browser with GPS and a selfie so my attendance is verified without visiting the branch office.*
  - **Acceptance Criteria:** Browser prompts for location & camera; selfie uploads directly to private S3 via pre-signed PUT URL; punch stores raw lat/lng, geofence distance match, and timestamp in UTC + branch timezone (optional reverse-geocoding map lookup deferred to V2); out-of-geofence punches flagged or blocked per policy.
- **Dependencies:** Module 2 (`ORG`), Module 3 (`EMP`), Workflow Builder.
- **Exception Scenarios:** Missing clock-out on a Night Shift auto-flags as *Missing Punch* after shift window + buffer; regularization requests for a locked payroll period are blocked (handled via next-month LOP reversal).

---

## Module 6: Leave Management (`LVE`)

- **Objective:** Automate leave accruals, policy rules, approvals, and payroll LWP/encashment calculations without manual spreadsheet tracking.
- **Primary Personas:** Employee, Reporting Manager, HR Head, Payroll Admin.

| Req ID | Requirement | Priority | Phase |
| :--- | :--- | :---: | :---: |
| `REQ-LVE-001` | Pre-configured Indian leave templates (**CL, SL, EL/PL, Comp-Off, Maternity, Paternity, Bereavement, LWP**) plus unlimited custom leave types mapped by Entity/Branch/Grade/Employment Type. | Must | MVP 1A |
| `REQ-LVE-002` | **Accrual, Ledger & Eligibility Engine:** Append-only `leave_ledger` (`SELECT FOR UPDATE` ACID lock), upfront/monthly/quarterly/pro-rata accrual, probation/tenure/gender/marital eligibility filters, carry-forward caps, year-end lapse, and **Leave Encashment** (year-end or F&F). | Must | MVP 1A |
| `REQ-LVE-003` | **Calendar, Cross-Month Split & Sandwich Rules:** Half-day leaves, configurable **Sandwich Leave** calculation (intervening weekends/holidays), **Cross-Month Leave LWP Split** (leave spanning two pay periods prorates paid/LWP days accurately to each month's payroll run), **Comp-Off expiry** window, optional negative-balance cap, and mandatory attachment triggers (e.g., medical certificate for SL > 2 days). | Must | MVP 1A |
| `REQ-LVE-004` | Multi-level leave approval, **Leave Cancellation/Revocation** (auto-restoring balance via ledger), **Team Leave Calendar** for managers, and audited **HR Manual Balance Adjustments**. | Must | MVP 1A |
| `REQ-LVE-005` | Automated Staffing-Conflict Guardrails (e.g., warn/block if >X% of department is off). | Should | V2 |

- **User Story (`US-LVE-01`):** *As an Employee, I want to see my real-time leave balances and apply for 3 days of Earned Leave with instant visibility into whether the intervening Sunday counts under Sandwich rules.*
  - **Acceptance Criteria:** Leave form dynamically calculates net chargeable days (including/excluding holidays & sandwich days) before submission; balance immediately moves to *Pending*; upon approval, Attendance marks those dates as *On Leave*.
- **Dependencies:** Module 2 (`ORG`), Module 5 (`ATT`), Workflow Builder.
- **Exception Scenarios:** Cancelling an approved leave after payroll lock is disallowed (HR processes LOP/balance adjustment in next cycle); overlapping leave dates are rejected.

---

## Module 7: Payroll Management & India Statutory Engine (`PAY`)

- **Objective:** Deliver accurate, auditable, Maker-Checker governed monthly payroll and upload-ready India statutory compliance powered by an effective-dated rules engine.
- **Primary Personas:** Payroll Admin, Finance Manager, Company Owner, Employee.

| Req ID | Requirement | Priority | Phase |
| :--- | :--- | :---: | :---: |
| `REQ-PAY-001` | **Configurable Salary Structures & Pay Groups:** Formula-based Earnings & Deductions (safe AST parser using Python `Decimal` only — zero `float`) + **Pay Groups** with custom attendance cutoffs (e.g., 25th–24th vs. 1st–31st), configurable **daily-rate denominator** (`calendar_days` / `fixed_30` / `working_days`), deterministic **rounding order** (per-component `ROUND_HALF_UP` to 2 decimals before summing Gross, then rule-pack statutory rounding), and mid-month pay-group transfer segmentation with combined monthly statutory deduplication. | Must | MVP 1A |
| `REQ-PAY-002` | **Automated Pay Run Engine, YTD Migration & Holds:** Attendance-linked **LOP & LOP Reversal**, mid-month pro-rata, automatic retrospective **Salary Revision Arrears**, **One-Time Ad-Hoc Inputs**, **Mid-Year YTD & Previous Employer (Form 12B) Migration Wizard** (with 3-layer validation & Owner/Finance sign-off), **Salary Hold (`on_hold`) + Off-Cycle Disbursement Release** (without double statutory deduction), **Loans/Advances**, and **Full & Final (F&F) Settlement**. | Must | MVP 1A |
| `REQ-PAY-003` | **Dry-Run Sandbox, Reconciliation & 2-Stage Lock Governance:** Isolated **Dry-Run (Sandbox) Payroll Mode** (zero side-effects, watermarked previews); Month-over-Month variance report; Maker-Checker approval transitioning to **Stage 1: `Approved (Pre-Disbursement)`** (unlockable by Owner + MFA) and **Stage 2: `Disbursed & Finalized`** (strictly immutable; post-disbursement fixes flow as Arrears/LOP Reversal). | Must | MVP 1A |
| `REQ-PAY-004` | **Outputs & Disbursement Files:** Branded, optionally **AES-256 Password-Protected PDF Payslips** (chunked Celery generation, formula hint only in email), **Bank Transfer Upload Files** (HDFC, ICICI, SBI, Axis, Kotak NEFT/RTGS), Payroll Register, and Cost-Center Accounting Summary. | Must | MVP 1A |
| `REQ-PAY-005` | **Effective-Dated India Statutory Compliance Engine:** Zero hardcoded rates, slabs, ceilings, or rounding rules; centrally versioned, jurisdiction-keyed rule packs for **EPF**, **ESI**, **State-wise PT**, **State-wise LWF**, **Income Tax / TDS** (Old & New Regimes), and **Gratuity** *(all statutory thresholds and rounding rules require CA/legal validation before publishing)*. | Must | MVP 1A |
| `REQ-PAY-006` | **Employee Tax Portal (ESS):** Regime selection (Old vs. New), Investment Declaration (ITD), Proof of Investment (POI) upload & Finance verification (`emp.documents.tax_proofs`), Form 12BB, and monthly TDS projection. | Must | MVP 1A |
| `REQ-PAY-007` | **Upload-Ready Compliance Files:** EPF **ECR** (`#~#`), **ESI** upload file, and State-wise **PT & LWF** summaries in **MVP 1A**; quarterly **Form 24Q** export and annual **Form 16 Part B** (+ Part A merge) in **MVP 1B** (consuming normalized `payroll_item_lines` recorded from Month 1). | Must | MVP 1A / 1B |
| `REQ-PAY-008` | Direct Bank-API auto-disbursal (RazorpayX / Cashfree) and Live Accounting Sync (Tally / Zoho Books). | Should | V2 |
| `REQ-PAY-009` | Additional Country Statutory Packs (UAE WPS, Singapore CPF, UK PAYE). | Could | V3 |

- **User Story (`US-PAY-01`):** *As a Payroll Administrator, I want to run monthly payroll for 200 employees across 3 Indian states, review the variance report against last month, route it to Finance for approval, and download bank transfer and EPF ECR files.*
  - **Acceptance Criteria:** Bulk payroll completes asynchronously within ≤30s for 500 employees; PT/LWF applies each employee's Branch State active rule version; `Approved (Pre-Disbursement)` can only be unlocked by Company Owner + MFA, while `Disbursed & Finalized` is strictly immutable; ECR file matches CA-verified EPFO delimiter spec.
- **Business Rules:** Statutory calculations always look up rule version where `effective_from <= pay_period_end AND (effective_to IS NULL OR effective_to >= pay_period_start)`; negative net pay flags an error blocking payroll lock until resolved (e.g., deferring loan EMI).
- **Dependencies:** Modules 2 (`ORG`), 3 (`EMP`), 5 (`ATT`), 6 (`LVE`), 9 (`EXP`), 10 (`EXT`).
- **Exception Scenarios:** Missing PAN triggers higher TDS warning per configured tax rule; missing UAN/ESIC flags employee in pre-payroll validation checklist before lock; mid-year branch state transfer splits PT/LWF by effective date.

---

## Module 8: Employee Self-Service Portal (`ESS`)

- **Objective:** Give employees a single, clean, mobile-responsive hub to manage daily HR tasks without contacting HR.
- **Primary Personas:** Employee (all users).

| Req ID | Requirement | Priority | Phase |
| :--- | :--- | :---: | :---: |
| `REQ-ESS-001` | Personalized ESS Dashboard (Punch-In/Out, Leave Balances, Upcoming Holidays, Pending Requests, Announcements, Birthdays/Work Anniversaries). | Must | MVP 1A |
| `REQ-ESS-002` | **Profile Self-Updates:** Instant edit for permitted fields (emergency contact, current address); HR-approval workflow for sensitive fields (bank account, PAN, legal name). | Must | MVP 1A |
| `REQ-ESS-003` | Unified **"My Requests"** tracker covering Leave, Attendance Regularization, Expenses (1B), Profile Changes, and Resignation (1B) with live approval status. | Must | MVP 1A |
| `REQ-ESS-004` | **Company Announcements** (targeted by All/Entity/Branch/Dept), **Policies & SOPs Library** with read-acknowledgment tracking, and privacy-safe **Directory & Org Chart**. | Must | MVP 1A |
| `REQ-ESS-005` | **Lightweight HR Query Tickets:** Submit categorized HR queries with attachments, comment thread, and `Open → In Progress → Resolved` tracking. | Must | MVP 1A |
| `REQ-ESS-006` | Full SLA-driven Multi-Department Helpdesk (HR/IT/Admin) with escalation timers & CSAT. | Should | V2 |

- **Dependencies:** Modules 3, 5, 6, 7, 9, 10.
- **Exception Scenarios:** Terminated/exited employees lose active ESS access automatically at midnight on LWD.

---

## Module 9: Expense & Reimbursement (`EXP`)

- **Objective:** Streamline employee expense claims, receipt verification, policy enforcement, and payroll reimbursement.
- **Primary Personas:** Employee, Reporting Manager, Finance Manager, Payroll Admin.

| Req ID | Requirement | Priority | Phase |
| :--- | :--- | :---: | :---: |
| `REQ-EXP-001` | Configurable **Expense Categories** (Travel, Fuel, Client Meals, Internet, Lodging, etc.) with **Policy Limits** (per claim, monthly cap, grade/role eligibility, receipt-required threshold). | Must | MVP 1B |
| `REQ-EXP-002` | ESS **Claim Submission** with multi-item line entries, photo/PDF receipt uploads, and real-time policy limit warnings. | Must | MVP 1B |
| `REQ-EXP-003` | Two-stage **Manager Approval → Finance Verification** workflow (supports partial approval with comment) and live status tracking. | Must | MVP 1B |
| `REQ-EXP-004` | **Payroll Integration:** Approved & verified claims auto-flow into next monthly payroll run as non-taxable/configured reimbursements, or can be marked settled off-cycle. | Must | MVP 1B |
| `REQ-EXP-005` | Receipt OCR auto-fill, GPS mileage/per-diem calculator, travel advances, and multi-currency expenses. | Should | V2 |

- **Dependencies:** Module 2 (`ORG`), Module 7 (`PAY`), Workflow Builder.
- **Exception Scenarios:** Claims exceeding policy limits are flagged clearly to approvers (hard block or soft warning per category config); duplicate receipt date+amount triggers warning.

---

## Module 10: Exit Management (`EXT`)

- **Objective:** Standardize resignations, notice periods, clearances, asset recovery, and accurate Full & Final settlements.
- **Primary Personas:** Employee, Reporting Manager, HR Head, IT/Finance Approvers, Payroll Admin.

| Req ID | Requirement | Priority | Phase |
| :--- | :--- | :---: | :---: |
| `REQ-EXT-001` | **Resignation Submission** (ESS) and **HR-Initiated Separation** (Termination, Contract End, Absconding, Retirement) with Manager & HR approval. | Must | MVP 1A *(HR)* / 1B *(ESS)* |
| `REQ-EXT-002` | **Notice Period Engine:** Auto-calculates LWD from policy; supports HR-approved early release, **Notice Buyout**, or **Notice Shortfall Recovery** feeding into F&F. | Must | MVP 1B |
| `REQ-EXT-003` | **Clearance Workflows & Asset Recovery:** Parallel department sign-offs (Manager, IT, Finance, HR) linked to Employee Asset Register (`REQ-ONB-004`). | Must | MVP 1B |
| `REQ-EXT-004` | **F&F Settlement Trigger:** Validates final attendance, leave encashment, gratuity, pending expenses, loan recoveries, and notice buyout/shortfall → generates F&F statement. | Must | MVP 1A |
| `REQ-EXT-005` | Auto-generated **Relieving & Experience Letters**, permanent separation record, and scheduled access revocation on LWD (via `auth_version` increment). | Must | MVP 1B |
| `REQ-EXT-006` | Custom **Exit Interview Surveys** with attrition analytics + **Alumni Self-Service Portal** (Form 16 / F&F downloads). | Should | V2 |

- **Dependencies:** Modules 3 (`EMP`), 4 (`ONB`), 5 (`ATT`), 6 (`LVE`), 7 (`PAY`).
- **Exception Scenarios:** Employee withdraws resignation before LWD → Manager & HR approve withdrawal → cancels clearance tasks and restores Active status.

---

## Module 11: Performance Management (`PMS`) — *Version 2 / 3*

- **Objective:** Enable structured goal alignment, periodic appraisals, and merit-based compensation growth for scaling organizations.
- **Primary Personas:** HR Head, Department Head, Reporting Manager, Employee.

| Req ID | Requirement | Priority | Phase |
| :--- | :--- | :---: | :---: |
| `REQ-PMS-001` | **Goals & KPI Management** with weightages, progress tracking, and alignment to department/company objectives. | Should | V2 |
| `REQ-PMS-002` | Configurable **Quarterly / Half-Yearly / Annual Review Cycles** with Employee Self-Assessment, Manager Review, Rating Scales, and Calibration. | Should | V2 |
| `REQ-PMS-003` | **Promotion & Increment Recommendations** linked to Compensation Revision (`REQ-EMP-004`) and Appraisal Letter generation. | Should | V2 |
| `REQ-PMS-004` | **360-Degree Peer/Subordinate Feedback**, continuous 1:1 check-ins, and **Performance Improvement Plans (PIPs)**. | Could | V3 |

---

## Module 12: Reports, Analytics & Cross-Cutting Platform Capabilities (`RPT` / `CAP`)

- **Objective:** Provide actionable visibility and no-code configurability across all modules.

| Req ID | Requirement | Priority | Phase |
| :--- | :--- | :---: | :---: |
| `REQ-RPT-001` | **Role-Based Dashboards** (Owner/Admin, HR, Payroll/Finance, Manager, Employee) displaying live KPIs and action queues. | Must | MVP 1A |
| `REQ-RPT-002` | **Standard Report Library (25+ Reports):** Headcount, Joiners, Attrition, Dept Workforce, Attendance, Absenteeism, Leave Utilization, Overtime, Payroll Cost, Salary Distribution, Tenure, Probation, Employee Movement, Statutory Registers (1A) + Expenses & Exit Analysis (1B)—filterable by Entity, Branch, Dept, Manager, Employee, Date Range; Excel/CSV/PDF export respecting RBAC scope. | Must | MVP 1A / 1B |
| `REQ-RPT-003` | Drag-and-drop **Custom Report Builder** and **Scheduled Auto-Email Reports**. | Should | V2 |
| `REQ-CAP-001` | **Approval Engine & Dynamic Workflow Builder:** Runtime `approval_instances` (pinned to `workflow_version` so mid-flight edits never corrupt active requests) enforcing **no self-approval** (auto-escalates to skip-level/HR Head), **SLA reminder/escalation timers**, and **deactivated-approver fallback** powering standard 1–2 level approvals in MVP 1A; **Conditional Multi-Step Workflow Builder UI & OOO Delegation** in MVP 1B. | Must | MVP 1A / 1B |
| `REQ-CAP-002` | **Notification Engine:** In-App + Email notifications with configurable templates and scheduled reminders (probation, contract/doc expiry, pending approvals, payslips). | Must | MVP 1A |
| `REQ-CAP-003` | **Global Search** (RBAC-scoped instant search across employees, requests, reports) & **Comprehensive Immutable Audit Trail**. | Must | MVP 1A |
| `REQ-CAP-004` | **SMS & WhatsApp Business Notifications**, **Public REST APIs & Webhooks**, and **Configurable Dashboard Layouts**. | Should | V2 |
| `REQ-CAP-005` | **Multi-Language (i18n) UI** (English in MVP with i18n keys wired; Hindi & international languages in V3). | Could | V3 |
