# ABsquareHR — Multi-Tenant SaaS HRMS & India Payroll Platform

ABsquareHR is the HRMS for ABsquare Solutions Pvt Ltd, served at `https://hrms.joinabsquare.com`.

The runtime database role is `absquarehr_app` and the migrator role is `absquarehr_migrator`. Interface tokens use the `--absquare-*` prefix.

Deploy notes are in `DEPLOYMENT_RUNBOOK.md`.

---

## Core Capabilities

- **Multi-Tenant Security & Identity:** Global `identities` decoupled from `tenant_memberships`, PostgreSQL 16 `FORCE ROW LEVEL SECURITY` running strictly on a non-owner runtime DB role (`absquarehr_app`), Redis `auth_version` sub-second revocation, TOTP MFA enforcement for privileged roles, and consent-based read-only Support Access grants (`SET TRANSACTION READ ONLY`).
- **Organization & Employee 360:** Multi-entity database schema, branches, departments, designations, grades, cost centers, pay groups, envelope-encrypted sensitive vault (PAN, bank account, Aadhaar last-4), non-overlapping `btree_gist` effective-dated job & compensation history, and bulk Excel employee import.
- **Attendance, Shifts & Leave Ledger:** Web/PWA GPS geofenced & selfie attendance with offline IndexedDB queue, fixed/night/rotational shift rosters, biometric push ingestion, append-only `leave_ledger` (CL/SL/EL/Comp-Off/LWP), sandwich rules, and cross-month LWP splitting.
- **India Payroll & Effective-Dated Compliance Engine:** Configurable salary formulas, Dry-Run sandbox vs. 2-Stage Payroll Lock (`Approved` → `Disbursed & Finalized`), arrears & LOP reversals, YTD mid-year imports, EPF (`ECR`), ESI, state-wise Professional Tax, LWF, New/Old Regime TDS engine, Form 24Q/Form 16 exports, and PDF payslips.
- **Workflows, Onboarding, Expenses & Exits:** Version-pinned runtime approval engine with SLA escalations & self-approval guards, Pre-Joiner KYC portal, asset tracking, expense claims with Finance verification, resignation & clearance workflows, and Full & Final (F&F) settlement.
- **Version 2 Suite (ATS, PMS, AI Co-Pilot & Enterprise Integrations):**
  - **Recruitment & ATS:** Requisition approvals, candidate pipeline, interview scorecards, public careers API, and PDF offer letters.
  - **Performance Management:** Review cycles, weighted OKRs/KPIs, self/manager/360 reviews, calibration, and appraisal-to-compensation handoff.
  - **AI HR Co-Pilot & Conversational Analytics:** PII-redacted assistant (`Ctrl+J`), grounded company policy Q&A with citations, human-confirmed announcement drafts, and zero-raw-SQL natural-language workforce analytics.
  - **Enterprise Integrations:** Balanced Tally Prime XML & Zoho Books CSV Payroll Journal Vouchers, RazorpayX/Cashfree direct payout batches, SSRF-safe HMAC-SHA256 webhooks, scoped public REST API keys, custom report builder, DLT SMS/WhatsApp configs, and OIDC/SAML Enterprise SSO.

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Frontend** | Next.js 15 (App Router, Standalone SSR), React 19, TypeScript 5.7 (`strict`), Tailwind CSS, TanStack Query, React Hook Form + Zod |
| **Backend API** | Python 3.12, FastAPI (OpenAPI 3.1), SQLAlchemy 2.0 Async (`asyncpg`), Pydantic v2, Alembic |
| **Data & Async** | PostgreSQL 16 (`FORCE RLS` + `btree_gist`), Redis 7, Celery (4 isolated queues: `critical_payroll`, `pdf_exports`, `notifications`, `bulk_imports`) |
| **Infrastructure** | Docker Compose, Caddy 2 (TLS 1.3), AWS Mumbai (`ap-south-1`), Terraform (`infra/terraform`) |

---

## Repository Structure

```text
├── apps/
│   ├── api/                 # FastAPI modular monolith, Alembic migrations, pytest suite
│   └── web/                 # Next.js 15 multi-role SaaS frontend & AI Co-Pilot drawer
├── docs/                    # Complete Product Blueprint, PRD, RBAC Matrix, ERD & Architecture ADRs
├── infra/
│   ├── docker/              # Postgres FORCE RLS bootstrap (init-db.sql) & Caddy reverse-proxy config
│   ├── scripts/             # Automated Single-VM AWS Mumbai (ap-south-1) UAT deployment script
│   └── terraform/           # Production AWS ECS Fargate + RDS + ElastiCache + S3 KMS IaC modules
├── docker-compose.yml       # Local developer Postgres + PgBouncer + Redis stack
└── docker-compose.uat.yml   # Full-stack containerized UAT / Staging deployment stack
```

---

## Local Development Quickstart

### 1. Start PostgreSQL 16 & Redis 7
```bash
docker compose up -d
```

### 2. Run Database Migrations, Seed Demo Workspace & Start FastAPI
```bash
cd apps/api
uv sync
uv run alembic upgrade head
uv run python scripts/seed_uat_demo.py
uv run uvicorn src.main:app --reload --port 8001
```

### 3. Start Next.js Frontend
```bash
cd apps/web
npm install
NEXT_PUBLIC_API_URL=http://localhost:8001/api/v1 npm run dev -- --port 3001
```

Open `http://localhost:3001` for the public landing page, then sign in at `/login` (API Swagger UI: `http://localhost:8001/docs`).

To set up a new company workspace, follow [docs/workspace-setup-guide.md](docs/workspace-setup-guide.md).

---

## Quality & Security Guardrails

```bash
cd apps/api
uv run ruff check src tests scripts
uv run mypy src scripts/seed_uat_demo.py scripts/verify_schema_drift.py
uv run python scripts/lint_migrations.py
uv run pytest
```

---

## CI/CD Pipeline (GitHub Actions + Passwordless AWS OIDC & SSM)

- **Continuous Integration (`.github/workflows/ci.yml`):** Runs automatically on every push and PR to `main` across 5 parallel gates:
  1. **Backend Gate:** `ruff` (incl. Bandit security rules), strict `mypy`, Expand-and-Contract Alembic migration linter, and full `pytest` suite.
  2. **PostgreSQL 16 `FORCE RLS` & Zero-Drift Integration Gate:** Spins up real PostgreSQL 16 + Redis 7 service containers, applies `init-db.sql` + all Alembic migrations, runs `scripts/verify_schema_drift.py` (verifying `0` ORM/DDL column drift and 100% `FORCE RLS` coverage), seeds `acme-india` as non-owner `absquarehr_app`, and runs live FastAPI E2E HTTP login/RLS smoke tests.
  3. **Frontend Gate:** Strict TypeScript (`tsc --noEmit`) and Next.js 15 standalone production build.
  4. **Docker Buildx Gate:** Multi-stage container build verification for `apps/api` and `apps/web` with GitHub Actions layer caching.
  5. **Terraform IaC Gate:** `terraform fmt -check` and `terraform validate` for `infra/terraform`.
- **Automatic AWS Mumbai UAT deployment (`.github/workflows/cd-uat.yml`):** Runs after `ABsquareHR CI Quality, Migration, Type & Security Gates` succeeds on `main` or `cursor/absquarehr-rebrand-3f8c`, and can also be started with `workflow_dispatch`. Authenticates with GitHub OIDC through `absquarehr-github-actions-role`, including the immutable subject `repo:sumiteagle007@371767532/ABsquareHR@1510024454`, fetches the target commit onto `absquarehr-uat-server`, recreates Caddy, and checks `https://hrms.joinabsquare.com/health`. A failed health check rolls the host back to the previous commit. GitHub starts this automatic deploy only after the workflow file is on `main`.
- **Production pipeline (`.github/workflows/cd-production-ecs.yml`):** Manual only. Production ECS has not been created. The workflow exits without deploying. The live site remains `https://hrms.joinabsquare.com`.

---

## Single-VM AWS Mumbai UAT Deployment

With AWS CLI v2 configured, run from PowerShell:

```powershell
powershell -ExecutionPolicy Bypass -File .\infra\scripts\deploy_aws_uat.ps1
```

The public host is already `hrms.joinabsquare.com`. Deploy notes are in `DEPLOYMENT_RUNBOOK.md`.
