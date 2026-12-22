"""FastAPI router for Payroll, Statutory Rules, 2-Stage Lock, Exports & ESS Tax Portal."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.identity.dependencies import get_tenant_db, require_permission
from src.payroll import service
from src.payroll.schemas import (
    AdhocInputCreateRequest,
    AdhocInputResponse,
    FinalizeStage2Request,
    Form16PartBResponse,
    Form24QExportResponse,
    HoldReleaseBatchRequest,
    HoldReleaseBatchResponse,
    LoanCreateRequest,
    LoanResponse,
    PayrollHoldToggleRequest,
    PayrollItemResponse,
    PayrollRunCreateRequest,
    PayrollRunResponse,
    PayslipUnlockDownloadRequest,
    ReconciliationResponse,
    SalaryStructureCreateRequest,
    SalaryStructureResponse,
    Stage1UnlockRequest,
    StatutoryRuleOut,
    TaxDeclarationResponse,
    TaxDeclarationUpsertRequest,
    TaxDeclarationVerifyRequest,
    YtdImportResponse,
    YtdImportUpsertRequest,
)

router = APIRouter(prefix="/payroll", tags=["Payroll & Statutory Compliance"])


@router.get("/statutory-rules", response_model=list[StatutoryRuleOut])
async def get_statutory_rules(
    _ctx: TenantContext = Depends(require_permission("statutory.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[StatutoryRuleOut]:
    return await service.list_statutory_rules(session)


@router.post("/statutory-rules/seed-defaults", response_model=list[StatutoryRuleOut])
async def seed_statutory_rules(
    ctx: TenantContext = Depends(require_permission("statutory.edit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[StatutoryRuleOut]:
    return await service.seed_default_india_statutory_rules(session, ctx)


@router.get("/structures", response_model=list[SalaryStructureResponse])
async def get_salary_structures(
    ctx: TenantContext = Depends(
        require_permission("emp.compensation.view", sensitive_flag="emp.compensation.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[SalaryStructureResponse]:
    return await service.list_salary_structures(session, ctx)


@router.post(
    "/structures",
    response_model=SalaryStructureResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_salary_structure(
    payload: SalaryStructureCreateRequest,
    ctx: TenantContext = Depends(
        require_permission("emp.compensation.create", sensitive_flag="emp.compensation.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> SalaryStructureResponse:
    return await service.create_salary_structure(session, ctx, payload)


@router.get("/ytd-imports", response_model=list[YtdImportResponse])
async def get_ytd_imports(
    financial_year: str | None = Query(default=None),
    ctx: TenantContext = Depends(
        require_permission("payroll.run.view", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[YtdImportResponse]:
    return await service.list_ytd_imports(session, ctx, financial_year)


@router.post("/ytd-imports", response_model=YtdImportResponse)
async def upsert_ytd_import(
    payload: YtdImportUpsertRequest,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.edit", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> YtdImportResponse:
    return await service.upsert_ytd_import(session, ctx, payload)


@router.post("/ytd-imports/{ytd_id}/sign-off", response_model=YtdImportResponse)
async def sign_off_ytd(
    ytd_id: uuid.UUID,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.approve", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> YtdImportResponse:
    return await service.sign_off_ytd_import(session, ctx, ytd_id)


@router.get("/adhoc-inputs", response_model=list[AdhocInputResponse])
async def get_adhoc_inputs(
    pay_year: int = Query(..., ge=2020, le=2100),
    pay_month: int = Query(..., ge=1, le=12),
    ctx: TenantContext = Depends(
        require_permission("payroll.run.view", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[AdhocInputResponse]:
    return await service.list_adhoc_inputs(session, ctx, pay_year, pay_month)


@router.post(
    "/adhoc-inputs",
    response_model=AdhocInputResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_adhoc_input(
    payload: AdhocInputCreateRequest,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.edit", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> AdhocInputResponse:
    return await service.create_adhoc_input(session, ctx, payload)


@router.get("/loans", response_model=list[LoanResponse])
async def get_loans(
    ctx: TenantContext = Depends(
        require_permission("payroll.run.view", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[LoanResponse]:
    return await service.list_employee_loans(session, ctx)


@router.post("/loans", response_model=LoanResponse, status_code=status.HTTP_201_CREATED)
async def create_loan(
    payload: LoanCreateRequest,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.edit", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> LoanResponse:
    return await service.create_employee_loan(session, ctx, payload)


@router.get("/runs", response_model=list[PayrollRunResponse])
async def get_payroll_runs(
    ctx: TenantContext = Depends(
        require_permission("payroll.run.view", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[PayrollRunResponse]:
    return await service.list_payroll_runs(session, ctx)


@router.post("/runs", response_model=PayrollRunResponse)
async def compute_payroll_run(
    payload: PayrollRunCreateRequest,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.create", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PayrollRunResponse:
    return await service.create_or_recompute_payroll_run(session, ctx, payload)


@router.get("/runs/{run_id}", response_model=PayrollRunResponse)
async def get_single_payroll_run(
    run_id: uuid.UUID,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.view", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PayrollRunResponse:
    return await service.get_payroll_run(session, ctx, run_id)


@router.delete("/runs/{run_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_sandbox_dry_run(
    run_id: uuid.UUID,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.edit", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    await service.purge_dry_run(session, ctx, run_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/runs/{run_id}/items", response_model=list[PayrollItemResponse])
async def get_payroll_run_items(
    run_id: uuid.UUID,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.view", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[PayrollItemResponse]:
    return await service.list_payroll_run_items(session, ctx, run_id)


@router.get("/runs/{run_id}/reconciliation", response_model=ReconciliationResponse)
async def get_run_reconciliation(
    run_id: uuid.UUID,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.view", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ReconciliationResponse:
    return await service.get_payroll_reconciliation(session, ctx, run_id)


@router.post("/items/{item_id}/hold", response_model=PayrollItemResponse)
async def toggle_item_hold(
    item_id: uuid.UUID,
    payload: PayrollHoldToggleRequest,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.edit", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PayrollItemResponse:
    return await service.toggle_payroll_item_hold(session, ctx, item_id, payload)


@router.post("/runs/{run_id}/submit", response_model=PayrollRunResponse)
async def submit_run_to_checker(
    run_id: uuid.UUID,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.edit", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PayrollRunResponse:
    return await service.submit_payroll_run_for_approval(session, ctx, run_id)


@router.post("/runs/{run_id}/approve-stage1", response_model=PayrollRunResponse)
async def approve_run_stage1(
    run_id: uuid.UUID,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.approve", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PayrollRunResponse:
    return await service.approve_payroll_stage1(session, ctx, run_id)


@router.post("/runs/{run_id}/unlock-stage1", response_model=PayrollRunResponse)
async def unlock_run_stage1(
    run_id: uuid.UUID,
    payload: Stage1UnlockRequest,
    ctx: TenantContext = Depends(
        require_permission("payroll.pre_disburse_unlock", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PayrollRunResponse:
    return await service.unlock_payroll_stage1(session, ctx, run_id, payload)


@router.post("/runs/{run_id}/finalize-stage2", response_model=PayrollRunResponse)
async def finalize_run_stage2(
    run_id: uuid.UUID,
    payload: FinalizeStage2Request,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.approve", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PayrollRunResponse:
    return await service.finalize_payroll_stage2(session, ctx, run_id, payload)


@router.post("/holds/release-batch", response_model=HoldReleaseBatchResponse)
async def release_held_salaries(
    payload: HoldReleaseBatchRequest,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.export", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> HoldReleaseBatchResponse:
    return await service.release_holds_batch(session, ctx, payload)


@router.get("/runs/{run_id}/exports/bank-neft", response_class=PlainTextResponse)
async def download_bank_neft(
    run_id: uuid.UUID,
    bank_format: str = Query(default="GENERIC_NEFT"),
    ctx: TenantContext = Depends(
        require_permission("payroll.run.export", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PlainTextResponse:
    csv_text = await service.export_run_bank_neft(session, ctx, run_id, bank_format)
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="neft_{run_id}.csv"'},
    )


@router.get("/runs/{run_id}/exports/epf-ecr", response_class=PlainTextResponse)
async def download_epf_ecr(
    run_id: uuid.UUID,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.export", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PlainTextResponse:
    ecr_txt = await service.export_run_epf_ecr(session, ctx, run_id)
    return PlainTextResponse(
        content=ecr_txt,
        media_type="text/plain",
        headers={"Content-Disposition": f'attachment; filename="epf_ecr_{run_id}.txt"'},
    )


@router.get("/runs/{run_id}/exports/esi", response_class=PlainTextResponse)
async def download_esi_csv(
    run_id: uuid.UUID,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.export", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PlainTextResponse:
    csv_text = await service.export_run_esi_csv(session, ctx, run_id)
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="esi_return_{run_id}.csv"'},
    )


@router.get("/runs/{run_id}/exports/pt-lwf", response_class=PlainTextResponse)
async def download_pt_lwf_csv(
    run_id: uuid.UUID,
    ctx: TenantContext = Depends(
        require_permission("payroll.run.export", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PlainTextResponse:
    csv_text = await service.export_run_pt_lwf_csv(session, ctx, run_id)
    return PlainTextResponse(
        content=csv_text,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="pt_lwf_{run_id}.csv"'},
    )


# ---------------------------------------------------------------------------
# Employee Self-Service (ESS) Payslips & Tax Portal Endpoints
# ---------------------------------------------------------------------------
@router.get("/my/payslips", response_model=list[PayrollItemResponse])
async def get_my_payslips(
    ctx: TenantContext = Depends(require_permission("payroll.payslip.self")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[PayrollItemResponse]:
    return await service.list_my_payslips(session, ctx)


@router.post("/my/payslips/{item_id}/pdf")
async def download_my_payslip_pdf(
    item_id: uuid.UUID,
    payload: PayslipUnlockDownloadRequest,
    ctx: TenantContext = Depends(require_permission("payroll.payslip.self")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    pdf_bytes = await service.download_my_payslip_pdf(
        session, ctx, item_id, payload.password
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="payslip_{item_id}.pdf"'},
    )


@router.get("/my/tax-declaration", response_model=TaxDeclarationResponse)
async def get_my_tax_declaration(
    financial_year: str = Query(default="2026-27"),
    ctx: TenantContext = Depends(require_permission("tax.self.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> TaxDeclarationResponse:
    return await service.get_my_tax_declaration(session, ctx, financial_year)


@router.put("/my/tax-declaration", response_model=TaxDeclarationResponse)
async def update_my_tax_declaration(
    payload: TaxDeclarationUpsertRequest,
    ctx: TenantContext = Depends(require_permission("tax.self.edit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> TaxDeclarationResponse:
    return await service.upsert_my_tax_declaration(session, ctx, payload)


@router.post("/tax-declarations/{declaration_id}/verify", response_model=TaxDeclarationResponse)
async def verify_tax_declaration(
    declaration_id: uuid.UUID,
    payload: TaxDeclarationVerifyRequest,
    ctx: TenantContext = Depends(
        require_permission("statutory.approve", sensitive_flag="emp.documents.tax_proofs")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> TaxDeclarationResponse:
    return await service.verify_employee_tax_declaration(
        session, ctx, declaration_id, payload
    )


@router.get("/filings/form-24q", response_model=Form24QExportResponse)
async def get_form_24q_filing(
    legal_entity_id: uuid.UUID = Query(...),
    financial_year: str = Query(default="2026-27"),
    quarter: str = Query(default="Q3"),
    ctx: TenantContext = Depends(
        require_permission("statutory.export", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Form24QExportResponse:
    return await service.export_form_24q(
        session,
        ctx,
        legal_entity_id=legal_entity_id,
        financial_year=financial_year,
        quarter=quarter,
    )


@router.get("/filings/form-16/{employee_id}", response_model=Form16PartBResponse)
async def get_employee_form_16(
    employee_id: uuid.UUID,
    financial_year: str = Query(default="2026-27"),
    ctx: TenantContext = Depends(
        require_permission("statutory.export", sensitive_flag="payroll.run.view")
    ),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Form16PartBResponse:
    return await service.get_employee_form16_response(
        session, ctx, employee_id=employee_id, financial_year=financial_year
    )


@router.get("/my/form-16/pdf")
async def get_my_form_16_pdf(
    financial_year: str = Query(default="2026-27"),
    ctx: TenantContext = Depends(require_permission("tax.self.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> Response:
    pdf_bytes = await service.download_my_form16_pdf(session, ctx, financial_year)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="form16_part_b_{financial_year}.pdf"'
        },
    )
