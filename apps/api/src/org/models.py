"""Organization domain models (Legal Entities, Branches, Grades, Cost Centers, Depts, PayGroups)."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from src.core.models import Base, TenantScopedMixin, uuid7


class LegalEntity(TenantScopedMixin, Base):
    """Legal entity within a tenant (supports single-entity UI default & multi-entity growth)."""

    __tablename__ = "legal_entities"
    __table_args__ = (UniqueConstraint("tenant_id", "id", name="uq_legal_entities_tenant_id"),)

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    is_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    pan: Mapped[str | None] = mapped_column(String(20), nullable=True)
    tan: Mapped[str | None] = mapped_column(String(20), nullable=True)
    pf_est_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    esi_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    pt_reg_no: Mapped[str | None] = mapped_column(String(50), nullable=True)
    lwf_reg_no: Mapped[str | None] = mapped_column(String(50), nullable=True)
    logo_s3_key: Mapped[str | None] = mapped_column(Text, nullable=True)


class Branch(TenantScopedMixin, Base):
    """Work location / branch mapped to State/Country for PT, LWF, Holiday & Geo-fencing."""

    __tablename__ = "branches"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_branches_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_branches_legal_entity",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    state_code: Mapped[str] = mapped_column(String(16), nullable=False)
    country_code: Mapped[str] = mapped_column(
        String(8), nullable=False, default="IN", server_default=text("'IN'")
    )
    timezone: Mapped[str] = mapped_column(
        String(64), nullable=False, default="Asia/Kolkata", server_default=text("'Asia/Kolkata'")
    )
    lat: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    lng: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    geofence_radius_m: Mapped[int | None] = mapped_column(Integer, nullable=True)
    allowed_ips_jsonb: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )


class Grade(TenantScopedMixin, Base):
    """Optional employee grade/band for policy and expense limits."""

    __tablename__ = "grades"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_grades_tenant_id"),
        UniqueConstraint("tenant_id", "legal_entity_id", "code", name="uq_grades_tenant_entity_code"),
        ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_grades_legal_entity",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    level_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default=text("1"))


class CostCenter(TenantScopedMixin, Base):
    """Optional accounting cost center for payroll JV grouping."""

    __tablename__ = "cost_centers"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_cost_centers_tenant_id"),
        UniqueConstraint("tenant_id", "legal_entity_id", "code", name="uq_cost_centers_tenant_entity_code"),
        ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_cost_centers_legal_entity",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    code: Mapped[str] = mapped_column(String(50), nullable=False)


class Department(TenantScopedMixin, Base):
    """Department or sub-department within a legal entity."""

    __tablename__ = "departments"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_departments_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_departments_legal_entity",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "parent_dept_id"],
            ["departments.tenant_id", "departments.id"],
            name="fk_departments_parent",
        ),
        ForeignKeyConstraint(
            ["tenant_id", "head_employee_id"],
            ["employees.tenant_id", "employees.id"],
            name="fk_departments_head_emp",
            use_alter=True,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    parent_dept_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    code: Mapped[str] = mapped_column(String(50), nullable=False)
    head_employee_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)


class Designation(TenantScopedMixin, Base):
    """Job title / designation optionally mapped to a Grade."""

    __tablename__ = "designations"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_designations_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "grade_id"],
            ["grades.tenant_id", "grades.id"],
            name="fk_designations_grade",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    grade_id: Mapped[uuid.UUID | None] = mapped_column(PG_UUID(as_uuid=True), nullable=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    code: Mapped[str] = mapped_column(String(50), nullable=False)


class PayGroup(TenantScopedMixin, Base):
    """Payroll group defining custom attendance cutoffs & daily-rate denominator."""

    __tablename__ = "pay_groups"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_pay_groups_tenant_id"),
        ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_pay_groups_legal_entity",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    pay_day_of_month: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default=text("1"))
    attendance_cutoff_start_day: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default=text("1")
    )
    attendance_cutoff_end_day: Mapped[int] = mapped_column(
        Integer, nullable=False, default=31, server_default=text("31")
    )
    day_calc_basis: Mapped[str] = mapped_column(
        String(32), nullable=False, default="calendar_days", server_default=text("'calendar_days'")
    )


class EmployeeIdSeries(TenantScopedMixin, Base):
    """Configurable auto-numbering series for employee codes."""

    __tablename__ = "employee_id_series"
    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_emp_id_series_tenant_id"),
        UniqueConstraint(
            "tenant_id", "legal_entity_id", "employment_type", name="uq_emp_id_series_type"
        ),
        ForeignKeyConstraint(
            ["tenant_id", "legal_entity_id"],
            ["legal_entities.tenant_id", "legal_entities.id"],
            name="fk_emp_id_series_legal_entity",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid7)
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        PG_UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False
    )
    legal_entity_id: Mapped[uuid.UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    employment_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="full_time", server_default=text("'full_time'")
    )
    prefix: Mapped[str] = mapped_column(
        String(20), nullable=False, default="EMP-", server_default=text("'EMP-'")
    )
    next_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default=text("1"))
    padding_width: Mapped[int] = mapped_column(
        Integer, nullable=False, default=4, server_default=text("4")
    )
