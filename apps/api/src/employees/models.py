"""Employee Master, Sensitive Vault, Contacts, Effective-Dated History & Document ORM models."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Numeric,
    PrimaryKeyConstraint,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.core.models import AuditMixin, Base, TenantScopedMixin, uuid7


class Employee(TenantScopedMixin, Base):
    """Core employee record with composite tenant FKs & atomic sync with job history."""

    __tablename__ = "employees"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_employees_tenant_id"),
        UniqueConstraint("tenant_id", "legal_entity_id", "emp_code", name="uq_employees_entity_emp_code"),
        UniqueConstraint("tenant_id", "emp_code", name="uq_employees_tenant_emp_code"),
        UniqueConstraint("tenant_id", "work_email", name="uq_employees_tenant_work_email"),
        ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_emp_legal_entity",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "membership_id"],
            ["tenant_memberships.tenant_id", "tenant_memberships.id"],
            name="fk_emp_membership",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "branch_id"],
            ["branches.tenant_id", "branches.id"],
            name="fk_emp_branch",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "dept_id"],
            ["departments.tenant_id", "departments.id"],
            name="fk_emp_dept",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "designation_id"],
            ["designations.tenant_id", "designations.id"],
            name="fk_emp_designation",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "grade_id"],
            ["grades.tenant_id", "grades.id"],
            name="fk_emp_grade",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "manager_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_emp_manager",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "dotted_manager_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_emp_dotted_manager",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "cost_center_id"],
            ["cost_centers.tenant_id", "cost_centers.id"],
            name="fk_emp_cost_center",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "pay_group_id"],
            ["pay_groups.tenant_id", "pay_groups.id"],
            name="fk_emp_pay_group",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    membership_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    branch_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    dept_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    designation_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    grade_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    manager_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    dotted_manager_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    cost_center_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    pay_group_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)

    emp_code: Mapped[str] = mapped_column(String(64), nullable=False)
    first_name: Mapped[str] = mapped_column(String(120), nullable=False)
    last_name: Mapped[str] = mapped_column(String(120), nullable=False)
    work_email: Mapped[str] = mapped_column(String(320), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    dob: Mapped[date | None] = mapped_column(Date, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(32), nullable=True)
    employment_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="full_time", server_default=text("'full_time'")
    )
    employee_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="probation", server_default=text("'probation'")
    )
    doj: Mapped[date] = mapped_column(Date, nullable=False)
    probation_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    contract_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    custom_fields_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )


class EmployeeSensitiveData(AuditMixin, Base):
    """Encrypted PAN/bank & masked Aadhaar separated for field-level security."""

    __tablename__ = "employee_sensitive_data"
    __table_args__ = (
        PrimaryKeyConstraint("tenant_id", "employee_id", name="pk_emp_sensitive_data"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_emp_sensitive_employee",
        ),
    )

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    pan_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    aadhaar_last4: Mapped[str | None] = mapped_column(String(4), nullable=True)
    uan: Mapped[str | None] = mapped_column(String(32), nullable=True)
    esic_no: Mapped[str | None] = mapped_column(String(32), nullable=True)
    bank_account_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    bank_ifsc: Mapped[str | None] = mapped_column(String(16), nullable=True)
    bank_name: Mapped[str | None] = mapped_column(String(150), nullable=True)


class EmployeeContactNominee(TenantScopedMixin, Base):
    """Emergency contacts, dependents, and PF/Gratuity nominees."""

    __tablename__ = "employee_contacts_nominees"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_emp_contacts_employee",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    record_type: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    relation: Mapped[str] = mapped_column(String(64), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    nomination_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)


class EmployeeJobHistory(TenantScopedMixin, Base):
    """Immutable effective-dated job history (guarded by PostgreSQL EXCLUDE USING gist)."""

    __tablename__ = "employee_job_history"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_job_hist_employee",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "branch_id"], ["branches.tenant_id", "branches.id"], name="fk_job_hist_branch"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "dept_id"], ["departments.tenant_id", "departments.id"], name="fk_job_hist_dept"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "designation_id"],
            ["designations.tenant_id", "designations.id"],
            name="fk_job_hist_designation",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "grade_id"], ["grades.tenant_id", "grades.id"], name="fk_job_hist_grade"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "manager_id"], ["employees.tenant_id", "employees.id"], name="fk_job_hist_manager"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "pay_group_id"],
            ["pay_groups.tenant_id", "pay_groups.id"],
            name="fk_job_hist_pay_group",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    branch_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    dept_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    designation_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    grade_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    manager_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    pay_group_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    change_reason: Mapped[str] = mapped_column(String(64), nullable=False)


class EmployeeCompHistory(TenantScopedMixin, Base):
    """Immutable effective-dated compensation history (guarded by EXCLUDE USING gist)."""

    __tablename__ = "employee_comp_history"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_employee_comp_history_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_comp_hist_employee",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "salary_structure_id"],
            ["salary_structures.tenant_id", "salary_structures.id"],
            name="fk_comp_hist_salary_structure",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    salary_structure_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    annual_ctc: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    monthly_gross: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    components_jsonb: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb")
    )
    revision_reason: Mapped[str] = mapped_column(String(128), nullable=False)
    arrears_processed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )


class EmployeeDocument(TenantScopedMixin, Base):
    """Document vault metadata with sensitivity class (kyc vs tax_proofs) & malware scan status."""

    __tablename__ = "employee_documents"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_emp_docs_employee",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    doc_type: Mapped[str] = mapped_column(String(64), nullable=False)
    sensitivity_class: Mapped[str] = mapped_column(
        String(32), nullable=False, default="general", server_default=text("'general'")
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    s3_key: Mapped[str] = mapped_column(Text, nullable=False)
    scan_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="quarantined", server_default=text("'quarantined'")
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending", server_default=text("'pending'")
    )
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)


class DpdpConsent(Base):
    """Timestamped DPDP Act consent record."""

    __tablename__ = "dpdp_consents"
    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_dpdp_consents_employee",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    notice_version: Mapped[str] = mapped_column(String(32), nullable=False)
    consent_scope: Mapped[str] = mapped_column(String(64), nullable=False)
    accepted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=text("NOW()")
    )
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
