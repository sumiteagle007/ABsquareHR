# Deliverable 7: System Architecture

**Stack Baseline (`D-021`):** Python (FastAPI) + React / Next.js (TypeScript, Tailwind CSS) + PostgreSQL 16 (RLS) + Redis / Celery + AWS S3 on **AWS India (`ap-south-1` Mumbai)**.  
**Architecture Style:** **Modular Monolith** with clean internal domain boundaries and asynchronous background workers—delivering rapid SME development velocity while allowing compute-heavy domains (Payroll, Statutory Exports, Notifications) to scale independently as workers.

---

## 1. High-Level System Architecture Diagram

```mermaid
flowchart TB
    subgraph Clients["Client Layer (HTTPS / TLS 1.3)"]
        Web["Web App (Next.js + React + TypeScript)"]
        PWA["Mobile-Responsive PWA (ESS, GPS/Selfie Attendance)"]
        BioAPI["External Biometric Push / CSV Upload"]
    end

    subgraph Edge["AWS Edge & Network (ap-south-1 Mumbai)"]
        CF["Amazon CloudFront CDN + AWS WAF"]
        ALB["Application Load Balancer"]
    end

    subgraph AppTier["Application Tier (AWS ECS Fargate - Private Subnets)"]
        API["FastAPI Modular Monolith API (Python 3.12+)"]
        subgraph Domains["Domain Modules"]
            D1["Auth, RBAC & Tenant Context"]
            D2["Core HR, Onboarding & Exit"]
            D3["Attendance & Leave Engine"]
            D4["Payroll & Statutory Rule Engine"]
            D5["Expenses, Workflow & Reports"]
        end
        Workers["Celery Async Workers (Payroll, PDF Payslips, ECR/24Q, Excel Import, Alerts)"]
        Beat["Celery Beat Scheduler (Accruals, Expiry Alerts, Probation Reminders)"]
    end

    subgraph DataTier["Data & Storage Tier (Private Subnets - Encrypted AES-256)"]
        PG["Amazon RDS PostgreSQL 16 Multi-AZ (Row-Level Security)"]
        Redis["Amazon ElastiCache Redis (Sessions, Cache, Celery Broker)"]
        S3["Amazon S3 Private Buckets (KYC Docs, Payslips, Receipts, Exports)"]
    end

    subgraph External["External Services"]
        SES["Amazon SES (Transactional Email)"]
        PayGW["Razorpay / Stripe (SaaS Subscription & GST Billing)"]
        Obs["Observability (CloudWatch, Sentry, OpenTelemetry)"]
    end

    Web & PWA & BioAPI --> CF --> ALB --> API
    API --> Domains
    API --> PG & Redis & S3
    API --> PayGW
    Workers & Beat --> Redis & PG & S3 & SES
    API & Workers --> Obs
```

---

## 2. Frontend Architecture
- **Framework:** **Next.js (App Router) + React 18+ + TypeScript + Tailwind CSS** with an accessible component library (e.g., Radix UI / shadcn/ui) for crisp, consistent enterprise tables, forms, modals, and drawers.
- **PWA & Mobile Readiness:** Responsive layouts + Web App Manifest + Service Worker caching static assets + **IndexedDB Offline Punch Queue** (syncs automatically on `online`, `visibilitychange` for iOS Safari reliability, and manual "Sync Now" banner; flags >5 min client-vs-server clock drift for manager review).
- **State & Data Fetching:** TanStack Query (server state caching, optimistic updates, pagination; executes `queryClient.clear()` immediately on workspace switch) + React Hook Form + Zod schema validation.
- **i18n Ready (`D-020`):** `next-intl` string keys wired across UI components from Day 1 (English default; zero hardcoded UI copy).
- **Role-Aware Shell:** Navigation menu, dashboard widgets, and action buttons dynamically render based on the authenticated user's effective permission claims (strictly reinforced by backend API checks).

---

## 3. Backend Architecture (Python / FastAPI)
- **Modular Monolith Structure:**
  - `src/platform/` — Tenants, Subscriptions, Billing webhooks, Support Access Grants, Statutory Rule Packs.
  - `src/identity/` — Auth, JWT, TOTP/Email MFA, RBAC evaluator, Data-Scope query builder.
  - `src/org/` — Legal Entities, Branches, Departments, Designations, Policies.
  - `src/employees/` — Pre-Joiners, Employee Master, Effective-Dated Job/Comp History, Documents, Assets, Excel Importer.
  - `src/attendance/` — Punches, Geo-Fence/IP checks, Shift/Roster Engine, OT, Regularization.
  - `src/leave/` — Leave Policy Engine, Accrual Calculator, Sandwich Evaluator, Balances.
  - `src/payroll/` — Formula Parser (safe AST evaluator—no `eval()`), Monthly Pay Run Engine, Arrears/LOP/F&F, **Effective-Dated India Statutory Engine**, Bank & Return File Generators (ECR, ESI, 24Q, Form 16 PDF via WeasyPrint).
  - `src/expenses/` — Categories, Policy Caps, Claims, Verification.
  - `src/exit/` — Resignation, Notice Buyout, Clearances, F&F Trigger, Letter Generator.
  - `src/workflows/` — Dynamic Multi-Step Conditional Approval Engine.
  - `src/reports/` — RBAC-scoped analytical queries & async Excel/PDF exporters.
- **Async Background Processing (Celery + Redis — 4 Isolated Priority Queues):**
  - Partitioned into 4 dedicated queues with independent ECS Fargate worker autoscaling so heavy imports never starve payroll or attendance bursts:
    1. `critical_payroll` — Monthly payroll runs (partitioned by `pay_group_id`) & statutory calculations.
    2. `pdf_exports` — Chunked AES-256 PDF payslips (25/chunk), ECR/ESI/24Q/Form 16 files, and Tenant Data Takeout ZIPs.
    3. `notifications` — In-app alerts, Amazon SES emails, and Celery Beat reminders (accruals, `leave_ledger` integrity checks, probation/doc expiry).
    4. `bulk_imports` — 1,000-row Excel employee/YTD import validation & commit.
- **API Design:** RESTful JSON under `/api/v1/`, OpenAPI 3.1 auto-generated docs, strict Pydantic v2 request/response validation, cursor/offset pagination, and idempotency keys on payroll and billing mutations.

---

## 4. Authentication, Security & Multi-Tenant Isolation
- **Authentication & Global Identity:** Global `identities` (`Argon2id` password hash + MFA) decoupled from `tenant_memberships`, allowing founders/CAs to switch workspaces cleanly. Short-lived **JWT Access Tokens (15 min)** carrying `av` (`auth_version`) + **HttpOnly Secure Refresh Tokens (7 days, rotating, revocable in Redis)**. Middleware validates `jwt.av == redis_auth_version` (<1ms) for **sub-second revocation** on role change or LWD exit.
- **MFA (`D-021`):** Stored on global `identities`; enforced if `identity.mfa_enabled` OR `target_tenant_role.requires_mfa` (`Platform Super Admin`, `Company Owner`, `Company Admin`, `Payroll Admin`, `Finance Manager`).
- **Tenant Context, Support Access & PgBouncer Middleware:** Extracts `tenant_id` exclusively from the signed JWT, opens an explicit DB transaction through PgBouncer (`transaction` pooling), and executes `SELECT set_config('app.current_tenant_id', :tid, true)` so **Fail-Closed `FORCE ROW LEVEL SECURITY`** guarantees zero cross-tenant leaks. For requests using a `support_access_grants` token, middleware re-verifies `expires_at > NOW() AND revoked_at IS NULL` on every request and executes **`SET TRANSACTION READ ONLY`** when `access_level = 'read_only'`.
- **Field-Level Encryption:** Sensitive columns (`pan_enc`, `bank_account_enc`, `mfa_secret_enc`) encrypted at application level using **AWS KMS Envelope Encryption** on top of RDS AES-256 disk encryption.

---

## 5. File Management, Notification & Integration Layers
- **File Management (AWS S3):** All uploads (KYC docs, selfies, expense receipts, payslips, Form 16) stored in private S3 buckets with tenant-prefixed keys (`tenants/{tenant_id}/{module}/{uuid}`), server-side KMS encryption, MIME/size validation, malware scan hook (GuardDuty S3 Malware Protection), and **short-lived (5-minute) pre-signed URLs** issued only after RBAC verification (`emp.documents.kyc` vs. `emp.documents.tax_proofs`). Attendance selfies resize client-side (<300KB WebP/JPEG) and upload **directly from browser → S3 via pre-signed PUT URL** so FastAPI never proxies binary images during peak punch bursts.
- **Notification Engine:** Event-driven internal bus (`leave.approved`, `payroll.published`, `doc.expiring`) → Celery notification worker renders templates and dispatches **In-App** (stored in DB + SSE/polling badge) and **Email (Amazon SES)** in MVP; pluggable provider interface ready for **SMS / WhatsApp Business** in V2.
- **Integration Layer:**
  - *MVP:* Razorpay/Stripe Billing webhooks, Biometric REST Push API (scoped API key per branch/device), Bank & Statutory file formatters.
  - *Version 2:* Tenant-scoped OAuth2/API-key Public REST APIs, outbound signed Webhooks, Tally/Zoho Books connectors, Google Workspace / Microsoft Entra ID SAML/OIDC SSO.

---

## 6. Hosting, Deployment & CI/CD (AWS `ap-south-1` Mumbai)
- **Infrastructure as Code:** Terraform managing VPC (public/private subnets across 2+ AZs), ECS Fargate services (API + Celery Workers), RDS PostgreSQL Multi-AZ, ElastiCache Redis, S3, CloudFront, WAF, and KMS.
- **Environments:** `dev` → `staging` (mirrors prod, used for CA statutory UAT) → `production`.
- **CI/CD & Zero-Downtime Migrations (GitHub Actions):** Lint & type-check (`ruff`, `mypy`, `tsc`) + **Alembic Migration Linter** (blocks non-concurrent indexes, unsafe `NOT NULL`, or same-release `DROP COLUMN`) → Unit + Payroll + RLS isolation tests → Docker build & Trivy scan → **Pre-Deploy ECS One-Off Migration Task** (strict Expand-and-Contract, `pg_advisory_lock`, `lock_timeout = 5s`, `statement_timeout = 60s`) → Zero-downtime rolling deploy to ECS Fargate.
- **Backups & DR:** RDS automated daily snapshots (35-day retention) + Point-in-Time Recovery (PITR) to the second + cross-region encrypted backup copy (`ap-south-2` Hyderabad) for disaster recovery.
