# Deliverable 9: Non-Functional Requirements (NFRs)

**Product:** ABsquareHR — Multi-Tenant SaaS HRMS  
**Target Scale:** 10 to 1,000+ employees per tenant; architected to support 1,000+ concurrent SME tenants on AWS India (`ap-south-1`).

---

## 1. Security & Multi-Tenant Isolation

| ID | Category | Requirement |
| :--- | :--- | :--- |
| `NFR-SEC-001` | **Tenant Isolation & Support Access** | Strict fail-closed isolation via non-superuser DB role, **`FORCE ROW LEVEL SECURITY` (`USING` + `WITH CHECK`)**, PgBouncer transaction-scoped `set_config(..., true)`, `STABLE` `app.current_tenant_id()` (`InitPlan`), and 100% composite `(tenant_id, id)` foreign keys. `read_only` Support Access tokens enforce **`SET TRANSACTION READ ONLY`** at the PostgreSQL layer + live per-request expiry/revocation checks. |
| `NFR-SEC-002` | **Authentication & Revocation** | Global `identities` decoupled from `tenant_memberships`; `Argon2id` hashing; 15-min JWTs carrying `auth_version` validated against Redis (<1ms) for **sub-second revocation**; `queryClient.clear()` on workspace switch. |
| `NFR-SEC-003` | **Multi-Factor Auth & RBAC** | Mandatory TOTP/Email MFA on global `identities` whenever personal MFA or target tenant role requires it; tuple-based `(role_permissions, role_data_scope)` evaluation + strict **No-Privilege-Escalation Rule**. |
| `NFR-SEC-004` | **Encryption** | **In Transit:** TLS 1.3 enforced across CloudFront, ALB, API, RDS, and Redis. **At Rest:** AES-256 on RDS, S3, and EBS + **AWS KMS application-level envelope encryption** for PAN, bank account numbers, and MFA secrets. |
| `NFR-SEC-005` | **File Storage & Quarantine Security** | Private S3 buckets (zero public access), tenant-prefixed paths, MIME/size allowlisting, GuardDuty S3 malware scanning (files remain `quarantined` and un-downloadable until scan passes `clean`), and 5-minute RBAC-validated pre-signed URLs. |
| `NFR-SEC-006` | **API & Web Security** | OWASP Top 10 controls: strict Pydantic input validation, parameterized SQLAlchemy queries, CSRF protection, rate limiting (WAF + Redis token bucket), CORS allowlisting, and safe AST formula parser (no `eval()`). |
| `NFR-SEC-007` | **Immutable Audit Trail** | Append-only `audit_logs` table (DB role lacks `UPDATE/DELETE` privileges) logging all logins, RBAC changes, salary revisions, payroll 2-stage locks & pre-disbursement unlocks, statutory exports, and Super Admin Support Access actions. |

---

## 2. Privacy & Regulatory Compliance (India DPDP Act & Global Readiness)

| ID | Requirement |
| :--- | :--- |
| `NFR-PRV-001` | **India Data Residency:** All Indian tenant databases, S3 documents, backups, and logs hosted exclusively in **AWS `ap-south-1` (Mumbai)** with DR copy in **AWS `ap-south-2` (Hyderabad)**. |
| `NFR-PRV-002` | **DPDP Act Consent & Notice:** Pre-Joiner and Employee ESS onboarding displays a clear, versioned Privacy Notice capturing explicit timestamped consent for processing personal, biometric/selfie, GPS, and KYC data. |
| `NFR-PRV-003` | **Data Minimization & Masking:** Aadhaar numbers are never stored in full plaintext—only the masked last 4 digits are retained (or tokenized if eSign is added in V2). GPS coordinates are captured only on punch action (never background tracking). |
| `NFR-PRV-004` | **Retention, Portability & Erasure:** Jurisdiction-configurable retention schedules *(exact statutory minimum periods per country/act verified by legal/CA counsel prior to launch — never hardcoded)*, **1-click Tenant Data Takeout Export** (async ZIP of CSVs, payroll registers, Form 16s, documents) upon cancellation, and post-retention anonymization/deletion. |
| `NFR-PRV-005` | **International Expansion Readiness:** Region-aware tenant routing so future EU (GDPR), UAE, or UK tenants can be pinned to regional AWS deployments without code changes. |

---

## 3. Performance & Scalability

| ID | Metric / Scenario | Target SLA |
| :--- | :--- | :--- |
| `NFR-PRF-001` | **API Latency (Standard CRUD & ESS)** | p95 ≤ 300ms; p99 ≤ 750ms under normal load. |
| `NFR-PRF-002` | **Frontend Page Load (LCP)** | ≤ 2.0s on 4G mobile connections (PWA). |
| `NFR-PRF-003` | **Attendance Peak Burst (9:00–10:00 AM IST)** | Sustain ≥ 500 punch-in requests/second without queueing delays via ECS Fargate auto-scaling and **Direct-to-S3 pre-signed PUT** selfie uploads (FastAPI never proxies binary images). |
| `NFR-PRF-004` | **Bulk Payroll & Encrypted PDF Payslips** | Compute monthly payroll for 500 employees in ≤ 30s (1,000 in ≤ 60s) via Pay-Group parallel Celery tasks; render & AES-256 encrypt 500 PDF payslips in ≤ 20s via 25-employee Celery chunks. |
| `NFR-PRF-005` | **Bulk Excel Import** | Validate and import 1,000 employee rows in ≤ 20 seconds asynchronously with progress feedback. |
| `NFR-PRF-006` | **Horizontal Scalability** | Stateless FastAPI and Celery containers auto-scale horizontally on CPU/queue depth; PostgreSQL read-replicas offload heavy analytical reports as tenant volume grows. |

---

## 4. Reliability, Availability & Disaster Recovery

| ID | Requirement | Target |
| :--- | :--- | :--- |
| `NFR-REL-001` | **Service Availability** | **99.9% uptime SLA** (≤ 43 min unplanned downtime/month), with zero-downtime rolling deployments. |
| `NFR-REL-002` | **Recovery Objectives** | **RPO ≤ 5 minutes** (RDS Multi-AZ + PITR continuous WAL archiving); **RTO ≤ 2 hours** (automated Terraform rebuild in `ap-south-2` DR region). |
| `NFR-REL-003` | **Idempotency & Job Safety** | Payroll runs, accrual jobs, and billing webhooks are strictly idempotent (safe to retry without duplicate payslips, double deductions, or double charges). |
| `NFR-REL-004` | **Backups Verification** | Automated daily encrypted snapshots (35-day retention) with quarterly automated restore drills. |

---

## 5. Observability & Maintainability

| ID | Requirement |
| :--- | :--- |
| `NFR-OBS-001` | **Structured Logging & Tracing:** JSON structured logs with `request_id` and `tenant_id` (zero PII/salary values in logs), distributed OpenTelemetry tracing, and Sentry error alerting. |
| `NFR-OBS-002` | **Proactive Monitoring:** CloudWatch/Prometheus alerts on API 5xx spikes, Celery dead-letter queues, RDS CPU/storage thresholds, and failed scheduled jobs (e.g., monthly leave accruals). |
| `NFR-MNT-001` | **Code Quality & Zero-Downtime Migrations:** Strict Python typing (`mypy`), TypeScript strict mode, ≥80% unit test coverage (≥95% on Payroll & Statutory Engine), CI Alembic Migration Linter, and Expand-and-Contract pre-deploy ECS migration tasks (`pg_advisory_lock`, `lock_timeout = 5s`). |
