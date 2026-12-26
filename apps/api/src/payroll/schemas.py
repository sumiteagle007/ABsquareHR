"""Pydantic v2 schemas for Payroll, Statutory Rules, 2-Stage Lock, Holds & ESS Tax Portal."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field


class StatutoryRuleOut(BaseModel):
    pack_id: uuid.UUID
    version_id: uuid.UUID
    country_code: str
    state_code: str | None
    rule_type: str
    name: str
    version_no: int
    effective_from: date
    effective_to: date | None
    status: str
    validated_by_ca: str | None
    rules_jsonb: dict[str, Any]


class SalaryComponentSchema(BaseModel):
    code: str = Field(..., min_length=1, max_length=48)
    name: str = Field(..., min_length=1, max_length=120)
    category: Literal["earning", "deduction"] = "earning"
    formula: str = Field(..., min_length=1, max_length=500)
    is_pf_wage: bool = False
    is_esi_wage: bool = True
    is_pt_wage: bool = True
    is_taxable: bool = True
    prorate_on_lop: bool = True


class SalaryStructureCreateRequest(BaseModel):
    legal_entity_id: uuid.UUID
    name: str = Field(..., min_length=2, max_length=150)
    description: str | None = None
    components: list[SalaryComponentSchema] = Field(..., min_length=1)


class SalaryStructureResponse(BaseModel):
    id: uuid.UUID
    legal_entity_id: uuid.UUID
    name: str
    description: str | None
    components: list[dict[str, Any]]
    is_active: bool


class YtdImportUpsertRequest(BaseModel):
    employee_id: uuid.UUID
    financial_year: str = Field(..., min_length=7, max_length=16, examples=["2026-27"])
    months_elapsed: int = Field(default=0, ge=0, le=11)
    ytd_gross: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    ytd_tds: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    ytd_epf: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    ytd_esi: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    ytd_pt: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    prev_emp_income: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    prev_emp_tds: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))


class YtdImportResponse(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    financial_year: str
    months_elapsed: int
    ytd_gross: Decimal
    ytd_tds: Decimal
    ytd_epf: Decimal
    ytd_esi: Decimal
    ytd_pt: Decimal
    prev_emp_income: Decimal
    prev_emp_tds: Decimal
    validation_status: str
    validation_warnings: list[str]
    signed_by_membership_id: uuid.UUID | None
    signed_at: datetime | None


class AdhocInputCreateRequest(BaseModel):
    employee_id: uuid.UUID
    pay_year: int = Field(..., ge=2020, le=2100)
    pay_month: int = Field(..., ge=1, le=12)
    component_code: str = Field(..., min_length=1, max_length=48)
    component_name: str = Field(..., min_length=1, max_length=120)
    category: Literal["earning", "deduction", "reimbursement", "bonus", "lop_reversal"] = "earning"
    amount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    is_taxable: bool = True
    lop_reversal_days: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    remarks: str | None = None


class AdhocInputResponse(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    pay_year: int
    pay_month: int
    component_code: str
    component_name: str
    category: str
    amount: Decimal
    is_taxable: bool
    lop_reversal_days: Decimal
    remarks: str | None


class LoanCreateRequest(BaseModel):
    employee_id: uuid.UUID
    loan_type: str = Field(..., min_length=2, max_length=64)
    principal_amt: Decimal = Field(..., gt=Decimal("0.00"))
    emi_amt: Decimal = Field(..., gt=Decimal("0.00"))
    start_year: int = Field(..., ge=2020, le=2100)
    start_month: int = Field(..., ge=1, le=12)


class LoanResponse(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    loan_type: str
    principal_amt: Decimal
    emi_amt: Decimal
    balance_amt: Decimal
    start_year: int
    start_month: int
    status: str


class PayrollRunCreateRequest(BaseModel):
    legal_entity_id: uuid.UUID
    pay_group_id: uuid.UUID
    pay_year: int = Field(..., ge=2020, le=2100)
    pay_month: int = Field(..., ge=1, le=12)
    is_dry_run: bool = False


class PayrollRunResponse(BaseModel):
    id: uuid.UUID
    legal_entity_id: uuid.UUID
    pay_group_id: uuid.UUID
    pay_year: int
    pay_month: int
    is_dry_run: bool
    status: str
    total_employees: int
    held_employees: int
    total_gross: Decimal
    total_deductions: Decimal
    total_employer_statutory: Decimal
    total_net: Decimal
    validation_summary: dict[str, Any]
    computed_by_membership_id: uuid.UUID | None
    approved_by_membership_id: uuid.UUID | None
    approved_at: datetime | None
    unlock_reason: str | None
    finalized_at: datetime | None


class PayrollItemLineResponse(BaseModel):
    component_code: str
    component_name: str
    category: str
    amount: Decimal
    taxable_amount: Decimal
    is_arrear: bool


class PayrollItemResponse(BaseModel):
    id: uuid.UUID
    payroll_run_id: uuid.UUID
    employee_id: uuid.UUID
    emp_code: str
    emp_name: str
    segment_start_date: date
    segment_end_date: date
    day_calc_basis: str
    denominator_days: Decimal
    paid_days: Decimal
    lop_days: Decimal
    gross_pay: Decimal
    total_deductions: Decimal
    employer_statutory: Decimal
    net_pay: Decimal
    payout_status: str
    hold_reason: str | None
    is_fnf: bool
    payslip_password_hint: str | None
    snapshot: dict[str, Any]
    lines: list[PayrollItemLineResponse]


class PayrollHoldToggleRequest(BaseModel):
    on_hold: bool
    reason: str | None = None


class Stage1UnlockRequest(BaseModel):
    mfa_code: str = Field(..., min_length=6, max_length=8)
    unlock_reason: str = Field(..., min_length=10, max_length=500)


class FinalizeStage2Request(BaseModel):
    password_protect_pdfs: bool = True
    mfa_code: str = Field(..., min_length=6, max_length=8)


class HoldReleaseBatchRequest(BaseModel):
    legal_entity_id: uuid.UUID
    payroll_item_ids: list[uuid.UUID] = Field(..., min_length=1)
    bank_format: Literal["HDFC", "ICICI", "SBI", "AXIS", "KOTAK", "GENERIC_NEFT"] = "GENERIC_NEFT"
    utr_reference: str | None = None


class HoldReleaseBatchResponse(BaseModel):
    batch_id: uuid.UUID
    bank_format: str
    total_items: int
    total_amount: Decimal
    neft_csv: str


class ReconciliationResponse(BaseModel):
    payroll_run_id: uuid.UUID
    prev_run_id: uuid.UUID | None
    headcount_delta: int
    gross_delta: Decimal
    net_delta: Decimal
    statutory_delta: Decimal
    employee_variances: list[dict[str, Any]]


class TaxDeclarationUpsertRequest(BaseModel):
    financial_year: str = Field(..., min_length=7, max_length=16)
    regime: Literal["new", "old"] = "new"
    declared_jsonb: dict[str, Decimal] = Field(default_factory=dict)
    proofs_s3_keys: list[str] = Field(default_factory=list)
    submit_for_verification: bool = False


class TaxDeclarationVerifyRequest(BaseModel):
    verified_jsonb: dict[str, Decimal]
    status: Literal["verified", "rejected"] = "verified"


class TaxDeclarationResponse(BaseModel):
    id: uuid.UUID
    employee_id: uuid.UUID
    financial_year: str
    regime: str
    declared_jsonb: dict[str, Any]
    verified_jsonb: dict[str, Any]
    proofs_s3_keys: list[str]
    verification_status: str
    projected_annual_tax: Decimal
    projected_monthly_tds: Decimal


class PayslipUnlockDownloadRequest(BaseModel):
    password: str | None = None


class Form24QExportResponse(BaseModel):
    financial_year: str
    quarter: str
    employer_tan: str
    challan_count: int
    deductee_row_count: int
    total_taxable_paid: Decimal
    total_tds_deposited: Decimal
    annexure_csv: str
    fvu_batch_txt: str


class Form16PartBResponse(BaseModel):
    financial_year: str
    assessment_year: str
    employer_name: str
    employer_tan: str
    employer_pan: str
    emp_code: str
    emp_name: str
    employee_pan: str
    regime: str
    gross_salary_17_1: Decimal
    prev_employer_income: Decimal
    exempt_allowances_sec10: Decimal
    standard_deduction_16ia: Decimal
    professional_tax_16iii: Decimal
    income_chargeable_salaries: Decimal
    chapter_via_deductions: Decimal
    net_taxable_income: Decimal
    tax_on_total_income: Decimal
    rebate_87a: Decimal
    surcharge: Decimal
    health_education_cess: Decimal
    total_tax_payable: Decimal
    total_tds_deducted: Decimal
    net_tax_payable_or_refund: Decimal
