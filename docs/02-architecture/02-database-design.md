# Deliverable 6: Multi-Tenant PostgreSQL Database Design *(v2.0 Hardened)*

**Database Engine:** PostgreSQL 16+ (AWS RDS Multi-AZ, `ap-south-1`, fronted by PgBouncer in `transaction` pooling mode)  
**Isolation Strategy:** Shared-schema multi-tenancy enforced via **Fail-Closed `FORCE ROW LEVEL SECURITY`** (`USING` + `WITH CHECK`) on a non-superuser app role, backed by composite `(tenant_id, id)` foreign keys across all tenant-scoped tables.  
**Primary Keys:** `UUIDv7` (time-ordered UUIDs for index locality and zero cross-tenant ID enumeration).  
**Standard Audit Columns (on all mutable tables):** `created_at`, `created_by`, `updated_at`, `updated_by`, `deleted_at` (soft-delete), `version` (optimistic locking).  

---

## 1. High-Level Entity Relationship Diagram (ERD)

```mermaid
erDiagram
    IDENTITIES ||--o{ TENANT_MEMBERSHIPS : joins
    TENANTS ||--o{ TENANT_MEMBERSHIPS : has
    TENANTS ||--o{ LEGAL_ENTITIES : owns
    TENANTS ||--o{ SUBSCRIPTIONS : billed_by
    TENANTS ||--o{ ROLES : defines
    TENANTS ||--o{ APPROVAL_WORKFLOWS : configures
    APPROVAL_WORKFLOWS ||--o{ APPROVAL_INSTANCES : spawns
    APPROVAL_INSTANCES ||--o{ APPROVAL_STEP_ACTIONS : logs
    TENANT_MEMBERSHIPS ||--o| EMPLOYEES : links_to
    TENANT_MEMBERSHIPS ||--o{ USER_ROLE_ASSIGNMENTS : holds
    ROLES ||--o{ USER_ROLE_ASSIGNMENTS : granted_to
    LEGAL_ENTITIES ||--o{ BRANCHES : operates
    LEGAL_ENTITIES ||--o{ DEPARTMENTS : contains
    LEGAL_ENTITIES ||--o{ PAY_GROUPS : defines
    LEGAL_ENTITIES ||--o{ EMPLOYEES : employs
    EMPLOYEES ||--o{ EMPLOYEE_JOB_HISTORY : tracks
    EMPLOYEES ||--o{ EMPLOYEE_COMP_HISTORY : tracks
    EMPLOYEES ||--o{ EMPLOYEE_DOCUMENTS : stores
    EMPLOYEES ||--o{ EMPLOYEE_ASSETS : assigned
    EMPLOYEES ||--o{ ATTENDANCE_PUNCHES : logs
    EMPLOYEES ||--o{ ATTENDANCE_DAILY : aggregates
    EMPLOYEES ||--o{ LEAVE_LEDGER : records
    EMPLOYEES ||--o{ LEAVE_BALANCES : caches
    EMPLOYEES ||--o{ LEAVE_REQUESTS : submits
    EMPLOYEES ||--o{ EXPENSE_CLAIMS : submits
    EMPLOYEES ||--o{ EXIT_REQUESTS : initiates
    EMPLOYEES ||--o{ PAYROLL_YTD_IMPORTS : migrates
    PAY_GROUPS ||--o{ PAYROLL_RUNS : executes
    PAYROLL_RUNS ||--o{ PAYROLL_ITEMS : contains
    PAYROLL_ITEMS ||--o{ PAYROLL_ITEM_LINES : details
    PAYROLL_ITEMS ||--o| PAYROLL_HOLDS : holds
    PAYROLL_HOLDS ||--o{ DISBURSEMENT_BATCHES : releases_via
    EMPLOYEES ||--o{ PAYROLL_ITEMS : paid_via
    STATUTORY_RULE_PACKS ||--o{ STATUTORY_RULE_VERSIONS : versions
```

---

## 2. Core Schema & Table Definitions

### 2.1 Platform & Global Identity Layer *(Platform-Owned — No Tenant RLS)*
| Table | Primary Key | Key Foreign Keys | Key Columns & Purpose |
| :--- | :--- | :--- | :--- |
| `identities` | `id (UUID)` | — | Global login identity (enables founders/CAs to access multiple tenants cleanly without RLS login bypass): `email (UNIQUE)`, `password_hash`, `mfa_enabled`, `mfa_secret_enc`, `is_platform_admin`, `last_login_at`, `status` |
| `tenants` | `id (UUID)` | — | `slug`, `name`, `status` (`trial/active/grace/suspended`), `country_code`, `multi_entity_enabled`, `settings_jsonb` |
| `subscription_plans` | `id (UUID)` | — | `code` (`starter/growth/scale`), `base_fee_inr`, `included_seats` (`25`), `pepm_inr`, `features_jsonb` |
| `subscriptions` | `id (UUID)` | `tenant_id`, `plan_id` | `billing_cycle`, `billed_seats` *(unique active + paid-in-month)*, `gateway_sub_id`, `current_period_end`, `gstin` |
| `support_access_grants` | `id (UUID)` | `tenant_id`, `granted_by_identity_id`, `super_admin_identity_id` | `access_level` (`read_only/edit`), `reason`, `expires_at`, `revoked_at` (`D-007`) |
| `statutory_rule_packs` | `id (UUID)` | — | `country_code` (`IN`), `state_code` (nullable), `rule_type` (`EPF/ESI/PT/LWF/TDS/GRATUITY`), `name` |
| `statutory_rule_versions` | `id (UUID)` | `rule_pack_id` | `version_no`, `effective_from`, `effective_to`, `rules_jsonb` *(slabs, ceilings, rates & statutory rounding rules)*, `status` (`draft/validated/published`), `validated_by_ca` |

### 2.2 Organization, Memberships, RBAC & Runtime Approvals *(Tenant-Owned — `FORCE RLS` + Composite `(tenant_id, id)` FKs)*
| Table | Primary Key | Key Foreign Keys | Key Columns & Purpose |
| :--- | :--- | :--- | :--- |
| `legal_entities` | `id (UUID)` | `tenant_id` | `name`, `is_default`, `pan`, `tan`, `pf_est_code`, `esi_code`, `pt_reg_no`, `lwf_reg_no`, `logo_s3_key` |
| `branches` | `id (UUID)` | `(tenant_id, legal_entity_id)` | `name`, `state_code`, `country_code`, `timezone`, `lat`, `lng`, `geofence_radius_m`, `allowed_ips_jsonb` |
| `departments` | `id (UUID)` | `(tenant_id, legal_entity_id)`, `(tenant_id, parent_dept_id)` | `name`, `code`, `head_employee_id` |
| `designations` | `id (UUID)` | `tenant_id`, `(tenant_id, grade_id)` (optional) | `name`, `code` |
| `grades` / `cost_centers` | `id (UUID)` | `(tenant_id, legal_entity_id)` | Optional org dimensions (`D-005`) |
| `tenant_memberships` | `id (UUID)` | `tenant_id`, `identity_id` | Links global `identities` to a tenant: `status`, `auth_version` *(incremented on role revoke/exit for <1s JWT invalidation)* |
| `roles` | `id (UUID)` | `tenant_id` | `name`, `is_system_template`, `permissions_jsonb` (`module.action`), `sensitive_flags_jsonb` |
| `user_role_assignments` | `id (UUID)` | `(tenant_id, membership_id)`, `(tenant_id, role_id)` | Evaluated as `(role_permissions, data_scope)` tuples: `data_scope`, `scope_entity_ids`, `scope_branch_ids`, `scope_dept_ids` |
| `approval_workflows` | `id (UUID)` | `tenant_id` | Config template: `module`, `workflow_version`, `conditions_jsonb`, `steps_jsonb`, `sla_escalation_hours`, `delegation_rules_jsonb` |
| `approval_instances` | `id (UUID)` | `(tenant_id, workflow_id)` | Polymorphic runtime state (`entity_type`, `entity_id`, `workflow_version` pinned at creation, `requester_membership_id`, `current_step`, `assigned_approver_membership_id`, `sla_due_at`, `status`). Enforces `UNIQUE (tenant_id, entity_type, entity_id) WHERE status = 'pending'`, no self-approval, and partial index `(tenant_id, assigned_approver_membership_id, status) WHERE status = 'pending'`. |
| `approval_step_actions` | `id (UUID)` | `(tenant_id, instance_id)` | `step_no`, `approver_membership_id`, `delegated_to_membership_id`, `decision`, `remarks`, `acted_at` |

### 2.3 Employee Master, Onboarding & Assets *(Tenant-Owned — RLS Enabled)*
| Table | Primary Key | Key Foreign Keys | Key Columns & Purpose |
| :--- | :--- | :--- | :--- |
| `pre_joiners` | `id (UUID)` | `tenant_id`, `legal_entity_id`, `branch_id` | `email`, `full_name`, `expected_doj`, `portal_token_hash`, `token_expires_at`, `status`, `submitted_data_jsonb` |
| `employees` | `id (UUID)` | `(tenant_id, legal_entity_id)`, `(tenant_id, membership_id)`, `(tenant_id, branch_id)`, `(tenant_id, dept_id)`, `(tenant_id, designation_id)`, `(tenant_id, manager_id)`, `(tenant_id, dotted_manager_id)`, `(tenant_id, cost_center_id)` | `emp_code` (`UNIQUE (tenant_id, legal_entity_id, emp_code)`), `first_name`, `last_name`, `dob`, `gender`, `employment_type`, `status` (`probation/active/notice/exited`), `doj`, `probation_end_date`, `contract_end_date`, `custom_fields_jsonb`. *(Note: `branch_id/dept_id/manager_id` are synced atomically in the same transaction as `employee_job_history`.)* |
| `employee_sensitive_data` | `employee_id (UUID)` | `(tenant_id, employee_id)` | Separated for strict field-level security: `pan_enc`, `aadhaar_last4`, `uan`, `esic_no`, `bank_account_enc`, `bank_ifsc`, `bank_name` |
| `employee_contacts_nominees` | `id (UUID)` | `(tenant_id, employee_id)` | `record_type` (`emergency/dependent/nominee`), `name`, `relation`, `phone`, `nomination_pct` |
| `employee_job_history` | `id (UUID)` | `(tenant_id, employee_id)` | `effective_from`, `effective_to`, `branch_id`, `dept_id`, `designation_id`, `grade_id`, `manager_id`, `pay_group_id`, `change_reason`. **PostgreSQL `EXCLUDE USING gist` (`btree_gist`)** physically prevents overlapping date ranges per `(tenant_id, employee_id)`. |
| `employee_comp_history` | `id (UUID)` | `(tenant_id, employee_id)`, `(tenant_id, salary_structure_id)` | `effective_from`, `effective_to`, `annual_ctc NUMERIC(14,2)`, `monthly_gross NUMERIC(14,2)`, `components_jsonb`, `revision_reason`, `arrears_processed`. **PostgreSQL `EXCLUDE USING gist` (`btree_gist`)** physically prevents overlapping date ranges per `(tenant_id, employee_id)`. |
| `employee_profile_change_requests` | `id (UUID)` | `(tenant_id, employee_id)` | Approval-gated ESS edits (bank/PAN/legal name): `field_group`, `proposed_values_jsonb`, `supporting_doc_s3_key`, `status` |
| `employee_documents` | `id (UUID)` | `(tenant_id, employee_id)` | `doc_type`, `sensitivity_class` (`kyc/tax_proofs/general`), `s3_key`, `scan_status` (`quarantined/clean/infected`), `verification_status`, `expiry_date` |
| `letter_templates` | `id (UUID)` | `(tenant_id, legal_entity_id)` | Branded HTML/Jinja2 templates for Appointment, Confirmation, Increment, Relieving, and Experience letters |
| `onboarding_tasks` | `id (UUID)` | `(tenant_id, employee_id)`, `(tenant_id, assigned_to_membership_id)` | `title`, `category` (`HR/IT/Manager/Employee`), `due_date`, `completed_at` |
| `employee_assets` | `id (UUID)` | `(tenant_id, employee_id)` | `asset_type`, `serial_no`, `issued_date`, `returned_date`, `return_condition`, `status` |
| `employee_disciplinary_records` | `id (UUID)` | `(tenant_id, employee_id)`, `(tenant_id, recorded_by_membership_id)` | HR-Head/Owner restricted (MVP 1B): `record_type` (`warning/show_cause/posh/compliance`), `incident_date`, `summary`, `attachment_s3_key`, `status` |

### 2.4 Attendance & Leave *(Tenant-Owned — RLS Enabled)*
| Table | Primary Key | Key Foreign Keys | Key Columns & Purpose |
| :--- | :--- | :--- | :--- |
| `shifts` | `id (UUID)` | `tenant_id` | `name`, `start_time`, `end_time`, `is_night_shift`, `grace_mins`, `min_full_day_mins`, `min_half_day_mins`, `ot_eligible` |
| `shift_rosters` | `id (UUID)` | `(tenant_id, employee_id)`, `(tenant_id, shift_id)` | Rotational shift assignments (MVP 1B): `roster_date`, `is_weekly_off` |
| `biometric_api_keys` | `id (UUID)` | `(tenant_id, branch_id)` | Scoped biometric push credentials: `device_id`, `key_hash`, `allowed_ips_jsonb`, `rotated_at`, `revoked_at` |
| `attendance_policies` | `id (UUID)` | `tenant_id` | `scope_level` (`company/branch/dept/employee`), `scope_ref_id`, `punch_pairing_mode` (`first_last/paired_hours`), `late_penalty_jsonb`, `weekly_off_jsonb`, `ot_rules_jsonb` |
| `holiday_calendars` | `id (UUID)` | `(tenant_id, branch_id)` | `year`, `holiday_date`, `name`, `is_optional` |
| `attendance_punches` | `id (UUID)` | `(tenant_id, employee_id)` | Immutable raw punches with `UNIQUE (tenant_id, employee_id, punch_time_utc, source)` deduplication: `punch_time_utc`, `server_received_utc`, `clock_drift_mins`, `is_offline_synced`, `verification_status`, `punch_type`, `source`, `device_id`, `lat`, `lng`, `selfie_s3_key`, `is_wfh`, `ip_address` |
| `attendance_daily` | `id (UUID)` | `(tenant_id, employee_id)`, `(tenant_id, shift_id)` | `work_date`, `status` (`present/half_day/absent/missing_punch/leave/holiday/wo`), `worked_mins`, `late_mins`, `ot_mins`, `is_locked` |
| `attendance_regularizations` | `id (UUID)` | `(tenant_id, employee_id)` | `work_date`, `requested_in`, `requested_out`, `reason`, `approval_status` |
| `leave_types` | `id (UUID)` | `tenant_id` | `code` (`CL/SL/EL/COFF/LWP`), `accrual_rules_jsonb`, `eligibility_jsonb`, `sandwich_enabled`, `carry_forward_cap`, `encashable` |
| `leave_ledger` | `id (UUID)` | `(tenant_id, employee_id)`, `(tenant_id, leave_type_id)` | **Append-only double-entry ledger** (`idempotency_key UNIQUE`, `entry_type` (`accrual/usage/cancel/encash/lapse/hr_adjust/policy_adjust`), `delta_days`, `ref_id`, `reason`, `created_at`) |
| `leave_balances` | `id (UUID)` | `(tenant_id, employee_id)`, `(tenant_id, leave_type_id)` | Derived summary cache updated atomically via `SELECT ... FOR UPDATE` inside `LeaveLedgerService`: `leave_year`, `opening`, `accrued`, `used`, `pending`, `encashed`, `lapsed` |
| `leave_requests` | `id (UUID)` | `(tenant_id, employee_id)`, `(tenant_id, leave_type_id)` | `start_date`, `end_date`, `chargeable_days`, `sandwich_days`, `attachment_s3_key`, `status` |

### 2.5 Payroll, Tax, Expenses & Exit *(Tenant-Owned — `FORCE RLS`)*
| Table | Primary Key | Key Foreign Keys | Key Columns & Purpose |
| :--- | :--- | :--- | :--- |
| `pay_groups` | `id (UUID)` | `(tenant_id, legal_entity_id)` | `name` (e.g., Salaried / Contract), `pay_day_of_month`, `attendance_cutoff_start_day`, `attendance_cutoff_end_day`, `day_calc_basis` (`calendar_days/fixed_30/working_days`) |
| `salary_structures` | `id (UUID)` | `(tenant_id, legal_entity_id)` | `name`, `components_formula_jsonb` (earnings/deductions, taxability, PF/ESI wage flags) |
| `payroll_ytd_imports` | `id (UUID)` | `(tenant_id, employee_id)` | Mid-year migration & Form 12B opening balances (`financial_year`, `is_opening_balance`, `ytd_gross`, `ytd_tds`, `ytd_epf`, `ytd_pt`, `prev_emp_income`, `signed_by`, `signed_at`) |
| `payroll_adhoc_inputs` | `id (UUID)` | `(tenant_id, employee_id)` | One-time monthly overrides (`pay_year`, `pay_month`, `component_code`, `amount`, `remarks`) |
| `payroll_runs` | `id (UUID)` | `(tenant_id, legal_entity_id)`, `(tenant_id, pay_group_id)` | `pay_year`, `pay_month`, `is_dry_run` *(sandbox flag)*, `status` (`draft/pending_approval/approved_pre_disbursement/disbursed_finalized`), `total_gross`, `total_net`, `approved_by`, `finalized_at` |
| `payroll_items` | `id (UUID)` | `(tenant_id, payroll_run_id)`, `(tenant_id, employee_id)` | Scoped to `(payroll_run_id, employee_id, segment_start_date, segment_end_date)`: `paid_days`, `lop_days`, `payout_status` (`ready/on_hold/disbursed`), `net_pay`, `payslip_snapshot_jsonb`, `payslip_s3_key` |
| `payroll_item_lines` | `id (UUID)` | `(tenant_id, payroll_item_id)` | **Normalized accounting lines** (range-partitioned by `pay_year`): `pay_year`, `pay_month`, `component_code`, `category` (`earning/deduction/statutory_ee/statutory_er/reimbursement/arrear`), `amount`, `taxable_amount` |
| `payroll_holds` & `disbursement_batches` | `id (UUID)` | `(tenant_id, payroll_item_id)` | Tracks held net pay (`status: held/released`) and off-cycle bank NEFT batches (for released holds or off-cycle expense payouts: `batch_type`, `utr_reference`, `disbursed_at`) without re-running statutory deductions |
| `payroll_reconciliation_snapshots` | `id (UUID)` | `(tenant_id, payroll_run_id)` | Persisted MoM variance summary (`prev_run_id`, `headcount_delta`, `gross_delta`, `employee_variances_jsonb`) |
| `employee_loans` | `id (UUID)` | `(tenant_id, employee_id)` | `loan_type`, `principal_amt NUMERIC(14,2)`, `emi_amt NUMERIC(14,2)`, `balance_amt NUMERIC(14,2)`, `start_month`, `status` |
| `tax_declarations` | `id (UUID)` | `(tenant_id, employee_id)` | `financial_year`, `regime` (`old/new`), `declared_jsonb`, `verified_jsonb`, `proofs_s3_keys`, `verification_status` |
| `expense_categories` | `id (UUID)` | `tenant_id` | `name`, `max_per_claim`, `max_monthly`, `receipt_required_above`, `grade_limits_jsonb` |
| `expense_claims` | `id (UUID)` | `(tenant_id, employee_id)` | `claim_number`, `total_amount NUMERIC(14,2)`, `approved_amount NUMERIC(14,2)`, `status`, `payout_mode` (`payroll/off_cycle`), `payroll_run_id`, `disbursement_batch_id` |
| `expense_claim_items` | `id (UUID)` | `(tenant_id, claim_id)`, `(tenant_id, category_id)` | `expense_date`, `amount NUMERIC(14,2)`, `description`, `receipt_s3_key` |
| `exit_requests` | `id (UUID)` | `(tenant_id, employee_id)` | `separation_type`, `resignation_date`, `calculated_lwd`, `approved_lwd`, `notice_buyout_days`, `status`, `fnf_payroll_item_id` |
| `exit_clearances` | `id (UUID)` | `(tenant_id, exit_request_id)`, `(tenant_id, approver_membership_id)` | `department` (`IT/Finance/Manager/HR`), `status`, `recovery_amount NUMERIC(14,2)`, `remarks` |

### 2.6 Engagement, Privacy, Notifications, Exports & Audit *(Tenant-Owned — `FORCE RLS`)*
| Table | Primary Key | Key Foreign Keys | Key Columns & Purpose |
| :--- | :--- | :--- | :--- |
| `announcements` / `policies` | `id (UUID)` | `tenant_id` | `title`, `content_or_s3_key`, `target_scope_jsonb`, `requires_ack` |
| `policy_acknowledgments` | `id (UUID)` | `(tenant_id, policy_id)`, `(tenant_id, employee_id)` | `acknowledged_at`, `ip_address` |
| `hr_queries` | `id (UUID)` | `(tenant_id, employee_id)`, `(tenant_id, assigned_to_membership_id)` | `category`, `subject`, `status` (`open/in_progress/resolved`), `messages_jsonb` |
| `notifications` | `id (UUID)` | `(tenant_id, recipient_membership_id)` | In-app & email delivery log: `channel` (`in_app/email`), `event_type`, `title`, `payload_jsonb`, `read_at`, `delivery_status` |
| `dpdp_consents` | `id (UUID)` | `(tenant_id, employee_id)` | Timestamped DPDP consent records: `notice_version`, `consent_scope` (`kyc/gps/selfie/payroll`), `accepted_at`, `ip_address` |
| `async_export_jobs` | `id (UUID)` | `(tenant_id, requested_by_membership_id)` | Tracks heavy reports & Tenant Data Takeout ZIPs: `job_type`, `status`, `s3_key`, `expires_at` |
| `audit_logs` | `id (UUID)` | `tenant_id`, `actor_identity_id` | **Append-only (INSERT only, no UPDATE/DELETE):** `action`, `entity_type`, `entity_id`, `before_jsonb`, `after_jsonb`, `ip_address`, `support_grant_id`, `created_at` |

---

## 3. Fail-Closed Multi-Tenant Row-Level Security (RLS) Enforcement
A `STABLE` SQL helper ensures PostgreSQL evaluates the tenant context **once per statement (`InitPlan`)** and **fails closed** (`NULL` → zero rows) if unset:
```sql
CREATE FUNCTION app.current_tenant_id() RETURNS uuid
LANGUAGE sql STABLE AS $$
  SELECT NULLIF(current_setting('app.current_tenant_id', true), '')::uuid;
$$;

ALTER TABLE employees ENABLE ROW LEVEL SECURITY;
ALTER TABLE employees FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_policy ON employees
  USING (tenant_id = app.current_tenant_id())
  WITH CHECK (tenant_id = app.current_tenant_id());
```
- The application connects as a **non-superuser, non-owner DB role** through PgBouncer (`transaction` pooling mode).
- Every FastAPI request and Celery task opens an explicit transaction and runs `SELECT set_config('app.current_tenant_id', :tid, true)` (`LOCAL` to transaction, auto-reset on commit/rollback).
- **Support Access DB-Level Guard (`BUG-002`):** When a request executes under a `support_access_grants` token, the FastAPI DB session middleware verifies `expires_at > NOW() AND revoked_at IS NULL` against DB/Redis on every request and immediately executes `SET TRANSACTION READ ONLY` whenever `access_level = 'read_only'`—physically preventing any DB write even if an API route check were misconfigured.
- Core tables enforce composite `(tenant_id, id)` unique constraints and foreign keys so cross-tenant references are impossible at the database level.
- Composite indexes lead with `(tenant_id, ...)` on all hot tables (`attendance_daily`, `payroll_item_lines`, `approval_instances` partial index).
