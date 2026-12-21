# Deliverable 10: Testing Strategy *(v2.0 Hardened)*

**Objective:** Ensure zero-defect payroll and statutory accuracy, airtight multi-tenant security, concurrency safety, and smooth UX across desktop and mobile PWA across MVP 1A and MVP 1B.

---

## 1. Testing Pyramid & Coverage Targets

| Test Layer | Tools | Scope & Target Coverage |
| :--- | :--- | :--- |
| **Unit Tests** | `pytest` (Python), `Vitest` (TS) | Domain logic: salary formula AST parser, LOP/pro-rata, arrears, sandwich leave, shift cross-midnight math, statutory rules. **Target: ≥95% on Payroll/Statutory, ≥80% overall.** |
| **Integration & API Tests** | `pytest` + `httpx` + Testcontainers (PostgreSQL + Redis) | End-to-end FastAPI endpoints, Celery tasks, PostgreSQL RLS enforcement, Alembic migrations, S3 pre-signed URLs, Razorpay webhook idempotency. |
| **UI / End-to-End (E2E)** | `Playwright` | Critical user journeys across Desktop & Mobile PWA viewports (Onboarding, Punch-In, Leave Approval, Payroll Run → Lock, Expense Claim, Exit F&F). |
| **Security & RBAC Tests** | Custom `pytest` security suite + OWASP ZAP + Trivy | Automated cross-tenant isolation tests, role × action permission matrix checks, field-level masking checks, container/dependency scanning. |
| **Performance & Load** | `k6` / `Locust` | 9:00 AM IST attendance burst simulation (500 RPS), 1,000-employee bulk payroll stress test, concurrent report exports. |

---

## 2. Payroll Calculation & Statutory Verification Strategy *(Critical)*

Because Payroll is our primary market wedge (`D-002`), it requires a dedicated **Golden Test Pack** validated by an Indian Chartered Accountant (CA) *(note: all statutory thresholds, contribution periods, and rounding rules below are illustrative test categories only—actual values must be loaded from CA-validated rule packs, never hardcoded)*:
1. **Golden Reference Scenarios (100+ automated test cases):**
   - Mid-month joiner & mid-month exit (pro-rata across 28/29/30/31-day months).
   - **Mid-Year YTD & Form 12B Migration:** Switching mid-financial-year, YTD validation, and YTD correction delta re-spreading across remaining months.
   - **Mid-Month Pay Group Transfers:** Segmented pay items with combined monthly statutory deduplication (preventing double PT or double statutory ceilings).
   - **Salary Hold & Off-Cycle Disbursement Release:** Verify held item accrues statutory liabilities in the original month, is excluded from primary NEFT file, and releases via `disbursement_batches` with zero double statutory deduction.
   - **Sandbox Dry-Run Isolation:** Verify `is_dry_run = true` produces identical math while asserting zero mutations to loan EMIs, expense statuses, attendance locks, or SES emails.
   - Retrospective salary revision spanning 3 prior months (arrears + recalculated EPF/ESI/TDS delta).
   - Attendance LOP + subsequent month LOP Reversal.
   - EPF: Active statutory wage ceiling vs. actual basic opt-in; VPF; exempt flags *(CA-validated rule pack)*.
   - ESI: Wage eligibility entry/exit & active statutory contribution-period lock behavior *(CA-validated rule pack)*.
   - Professional Tax (PT): Multi-state employees across configured state rule packs including periodic adjustment slabs and exemptions *(CA-validated rule pack)*.
   - Income Tax / TDS: Old Regime vs. New Regime slabs, exemptions, rebate, marginal relief, cess, mid-year regime/declaration changes, rounding rules, and missing-PAN rule *(CA-validated rule pack)*.
   - Gratuity eligibility *(CA-validated rule pack)* & F&F Settlement (Leave Encashment + Notice Buyout/Recovery + Loan recovery + Negative Net Pay block).
2. **Statutory File Format & Ledger Validation:** Automated schema/delimiter validators for EPF **ECR**, ESI upload, Form 24Q export (1B), Bank NEFT/RTGS files, and `payroll_item_lines` sum == `payroll_items.net_pay` reconciliation.
3. **Effective-Dated Rule Regression:** Verify publishing a new financial-year tax/PT rule pack never alters historical `Disbursed & Finalized` payroll runs.

---

## 3. Multi-Tenant, Concurrency & RBAC Security Test Suite
- **Fail-Closed `FORCE RLS` & PgBouncer Matrix:** Every API endpoint tested with Tenant A's JWT attempting to access Tenant B's UUIDs → `404`/`403`; verify unset `app.current_tenant_id` returns zero rows; verify composite `(tenant_id, id)` FK rejects cross-tenant inserts at DB level.
- **11-Role Tuple RBAC & No-Privilege-Escalation Automation:**
  - Verify multi-role user (`HR Executive` scoped to Branch A + `Manager` scoped to Direct Reportees in Branch B) cannot exercise HR Executive actions on Branch B reportees.
  - Verify `Company Admin` cannot edit a role to grant Compensation, Payroll, or Unlock permissions they do not hold (`403`).
  - Verify `Finance Manager` can access `emp.documents.tax_proofs` but receives `403` on `emp.documents.kyc` medical/BGV files.
  - Verify `auth_version` increment revokes active JWTs in <1 second.
  - Verify Platform Super Admin receives `403` on all tenant endpoints without an active, unexpired `support_access_grants` token.
- **2-Stage Payroll Lock Immutability:** Verify `Approved (Pre-Disbursement)` allows unlock only by `Company Owner` + MFA + reason, while `Disbursed & Finalized` rejects all edits/unlocks with `409 Conflict`.
- **Concurrency & Idempotency Tests:** Parallel leave-request double-spend test (`SELECT ... FOR UPDATE` on `leave_balances` + `leave_ledger` integrity check), duplicate biometric punch push deduplication, and idempotent Razorpay webhook replay.

---

## 4. User Acceptance Testing (UAT) & Beta Pilot
- **Phase 1 — Internal QA & CA Audit:** 2-week UAT on `staging` with synthetic 250-employee multi-state company data; CA signs off on parallel payroll run comparison against existing greytHR/Tally spreadsheets (target: ₹0.00 variance).
- **Phase 2 — Design Partner Pilot (3–5 Friendly SMEs):** Run 1–2 parallel shadow payroll cycles alongside their current process before live cutover to validate real-world edge cases, Excel migration UX, and mobile PWA punch reliability.

---

## 5. CI/CD Quality Gates (Mandatory Before Merge/Deploy)
1. Static analysis (`ruff`, `mypy`, `import-linter`, `eslint`, `tsc --noEmit`) + **Alembic Expand-and-Contract Migration Linter** pass with zero errors.
2. Unit + Integration + Fail-Closed RLS Security + Tuple RBAC + Payroll Golden Pack tests pass 100%.
3. Playwright smoke E2E suite (Desktop + 375px Mobile PWA) passes on staging build.
4. Docker image vulnerability scan (`Trivy`) reports zero Critical/High CVEs.
