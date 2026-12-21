# Deliverable 11: Product Roadmap *(v2.0 Staged MVP 1A / 1B)*

**Release Strategy:** Split MVP into two realistic, zero-rework commercial gates—**MVP 1A Launch Core (Months 1–4.5)** and **MVP 1B Fast-Follow (Months 5–7)**—so Indian SMEs can run accurate monthly payroll early while secondary builders and quarterly/annual tax filings ship right behind them. Followed by **Version 2 (Months 8–12)** and **Version 3 (Months 13–17)**.

---

## 1. Release Phasing Overview

```mermaid
flowchart LR
    P1A["MVP 1A (Months 1-4.5): Multi-Tenant RLS, 11 Roles, Employee Master + Excel Import, Web/PWA Attendance (Fixed+Night), Core Leave + Ledger, Rock-Solid India Payroll (YTD, Holds, Dry-Run, EPF/ESI/PT/LWF/TDS, ECR, Payslips, Bank Files), Unified Task Inbox, ESS, Core Reports"] --> P1B["MVP 1B (Months 5-7): Custom Role Builder, Conditional Workflow Builder + Dry-Run Simulator, Custom Fields, Pre-Joiner Portal & Assets, Disciplinary Records, Rotational Shifts, Expenses, Exit Clearances, Form 24Q & Form 16, Optional Dark Theme, Tenant Data Takeout"]
    P1B --> P2["Version 2 (Months 8-12): AI Assistant (Read-Only Policy Q&A + RBAC Search) & Conversational Analytics (Scale), Recruitment/ATS, Performance (KPIs & Reviews), Biometric Sync Agent, Native Mobile Apps, Bank/Tally APIs, Custom Reports, WhatsApp/SMS, SSO"]
    P2 --> P3["Version 3 (Months 13-17): 360 Feedback & PIPs, Multi-Language UI (Hindi + Regional), International Payroll Packs (UAE/SG/UK), Dedicated DB Option"]
```

---

## 2. Detailed Roadmap & Prioritization Matrix (MoSCoW)

### Phase 1A: MVP 1A — Launch Core (Months 1–4.5) — *MoSCoW: Must Have (Day 1)*
| Workstream | Key Deliverables | Business Value | Effort | Key Dependencies | Primary Risk & Mitigation |
| :--- | :--- | :---: | :---: | :--- | :--- |
| **1A-1. Hardened Platform & Auth** | Global `identities` + `tenant_memberships`, `FORCE RLS` + PgBouncer, `auth_version` Redis revocation, Mandatory MFA, Razorpay GST Billing (Active + Paid seat metering), Multi-Entity DB (single-entity UI), Support Access, Expand-and-Contract CI Migrations | Critical | High | AWS `ap-south-1` IaC | Cross-tenant leak → fail-closed RLS + composite FKs + automated security suite. |
| **1A-2. Core Org, 11 Fixed Roles & Runtime Approvals** | Branches (State/GPS/IP), Depts/Designations, 11 Role Templates (tuple `(perm, scope)` eval, no-privilege-escalation), `approval_instances` powering standard 1–2 level approvals | High | Medium | 1A-1 | Scope leak on multi-role → tuple-based evaluator unit tests. |
| **1A-3. Core HR & Day-1 Setup** | Effective-Dated Employee Master (Job & Comp History), Auto-ID, Bulk Excel Import Wizard, Day-1 Setup Checklist, Document Vault + Probation/Expiry Alerts | Critical | Medium | 1A-2, S3 | Migration friction → Excel validator with row-level preview. |
| **1A-4. Core Attendance & Leave Ledger** | Web (IP whitelist) + Mobile PWA (Direct-to-S3 Selfie, GPS/Geo-Fence, WFH, Field, Offline IndexedDB Queue), Biometric CSV/Idempotent API, Fixed & Night Shifts, Punch-Pairing, OT, Regularization, Full Leave Engine + Append-Only `leave_ledger` + Sandwich Rules | Critical | High | 1A-2, 1A-3 | Peak punch burst & double-spend → direct-to-S3 selfies + `SELECT FOR UPDATE` ledger lock. |
| **1A-5. Rock-Solid India Payroll** | Pay Groups, Formula AST Structures, Mid-Year YTD & Form 12B Migration, Ad-Hoc Inputs, LOP/Pro-Rata/Arrears/Loans/F&F, Salary Holds + Off-Cycle Release, Sandbox Dry-Run, 2-Stage Lock, Normalized `payroll_item_lines`, Effective-Dated EPF/ESI/PT/LWF/TDS + Rounding, ESS Tax Portal, Chunked AES-Encrypted PDF Payslips, Bank Files, EPF ECR & ESI/PT/LWF exports | **Critical (Core Wedge)** | **Very High** | 1A-3, 1A-4 | Statutory errors → 100+ CA Golden Test Pack + pilot shadow runs. |
| **1A-6. Core ESS, Unified Task Inbox & Reports** | Mobile-First PWA ESS Dashboard, **Unified Task & Action Inbox** (Priority, Due Dates, Aging + Approvals, Probation, Doc Verification & Payroll Exceptions), Approval-Gated Profile Updates, Announcements, Policies + Read-Ack, HR Queries, Activity Log Component, Table Column Resizing, Storybook, Role Dashboards & Core Standard Reports | High | Medium | 1A-3..1A-5 | Slow adoption → clean 375px mobile PWA + password-hinted payslip emails. |

### Phase 1B: MVP 1B — Fast-Follow Completeness (Months 5–7) — *MoSCoW: Must Have (Post-Launch)*
| Workstream | Key Deliverables | Business Value | Effort | Dependencies |
| :--- | :--- | :---: | :---: | :--- |
| **1B-1. No-Code Admin Builders & Dark Theme** | Custom Role Builder UI, Conditional Multi-Step Approval Workflow Builder UI + **Workflow Dry-Run Simulator** + OOO Delegation, No-Code Custom Fields Admin UI, **Optional Dark Theme** | High | Medium-High | 1A-2 (Schema already live) |
| **1B-2. Digital Onboarding, Disciplinary & Exits** | Pre-Joiner Self-Service KYC Portal, Onboarding Checklists, Asset Allocation Register, **Disciplinary / Compliance Records** (HR-Head/Owner restricted), ESS Resignation + Notice Buyout + Parallel Exit Clearances & Relieving/Experience Letters | High | Medium | 1A-3, 1A-5 |
| **1B-3. Rotational Shifts & Expenses** | Bulk Rotational Shift Rosters + Payroll-Linked Expense & Reimbursement Module (Categories, Policy Caps, Receipts, Manager → Finance Verification) | High | Medium | 1A-4, 1A-5 |
| **1B-4. Quarterly/Annual Tax & Portability** | Form 24Q Quarterly Export, Form 16 Part B (+ Part A Merge) consuming `payroll_item_lines`, and 1-Click Tenant Data Takeout ZIP Export | High | Medium | 1A-5 |

---

### Phase 2: Version 2 — Growth, Scale Plan & Ecosystem (Months 7–11) — *MoSCoW: Should Have*
| Capability | Business Value | Effort | Dependencies | Target Tier |
| :--- | :---: | :---: | :--- | :---: |
| **AI Assistant & Conversational Analytics** *(AWS Bedrock `ap-south-1`)*: Read-only Policy Q&A with citations, RBAC/RLS-scoped NL search, draft communications (human-confirmed), and NL → validated JSON filter reports (zero raw SQL, zero autonomous financial writes, PII-masked) | High | High | 1A-1, 1A-6 | Scale |
| **Recruitment & ATS** (Requisitions, Careers Page, Pipeline, Interviews, Offers) | High | High | M3 (Onboarding) | Growth / Scale |
| **Core Performance Management** (Goals/KPIs, Quarterly/Annual Reviews, Self + Manager Ratings, Increment Links) | High | High | M3 (Comp History) | Scale |
| **Native iOS & Android Mobile Apps** | High | High | MVP REST APIs | All Plans |
| **Real-Time Biometric Sync Agent** (eSSL, ZKTeco, Matrix) | High (Mfg/Retail) | Medium-High | M4 (Attendance API) | Growth / Scale |
| **Direct Bank-API Auto-Disbursal** (RazorpayX / Cashfree) & **Tally / Zoho Books Sync** | High | Medium | M5 (Payroll) | Growth / Scale |
| **Custom Report Builder & Scheduled Email Reports** | Medium-High | Medium-High | M6 (Reports) | Scale |
| **SMS & WhatsApp Business Notifications** | High (Field/Mfg) | Medium | Notification Bus | Growth / Scale |
| **Public REST APIs, Webhooks & Enterprise SSO (Google/Entra/SAML)** | High (250+ SMEs) | Medium | M1 (Identity) | Scale |
| **E-Signature (Aadhaar eSign/DocuSign), Exit Surveys & Alumni Portal, Receipt OCR** | Medium | Medium | M3, M6 | Growth / Scale |
| **SLA-Driven Multi-Department Helpdesk & Staffing-Conflict Leave Guardrails** | Medium | Medium | M4, M6 | Scale |

---

### Phase 3: Version 3 — Enterprise Scale & International Expansion (Months 12–16) — *MoSCoW: Could Have*
- **Advanced Performance Management:** 360-Degree Peer/Subordinate Feedback, Continuous 1:1 Check-ins, structured PIPs.
- **Multi-Language UI (i18n):** Hindi + major Indian regional languages (Tamil, Telugu, Marathi, Kannada, Gujarati) + international locales.
- **International Payroll & Compliance Packs:** UAE (WPS & End-of-Service Gratuity), Singapore (CPF/IRAS), UK (PAYE/NI)—leveraging our jurisdiction-agnostic Compliance Engine (`D-014`).
- **Dedicated Single-Tenant DB Deployment Option:** For regulated 1,000+ employee enterprise customers (`D-003`).

---

### Phase 4: Future Enhancements (Month 16+) — *MoSCoW: Won't Have (Current Release)*
- Predictive Attrition & Workforce Planning Analytics.
- Learning Management System (LMS) & Training Compliance Tracker.
- Auto-Shift Detection from raw punches & Corporate Card Expense Reconciliation.
