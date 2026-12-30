"""Sprint 5 tests: ESS scope targeting, Exit LWD/tenure math, RBAC report catalog & CSV export."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime

from src.ess.service import matches_target_scope
from src.exits.service import calculate_notice_lwd, calculate_service_tenure
from src.identity.rbac import DEFAULT_ROLE_TEMPLATES
from src.reports.schemas import ReportDataResponse
from src.reports.service import filter_catalog_for_actor, render_report_csv


def test_announcement_and_policy_target_scope_filtering() -> None:
    ent_a = uuid.uuid4()
    br_a = uuid.uuid4()
    br_b = uuid.uuid4()
    dept_eng = uuid.uuid4()
    dept_sales = uuid.uuid4()

    assert matches_target_scope(
        {"scope": "all"},
        legal_entity_id=ent_a,
        branch_id=br_a,
        dept_id=dept_eng,
    )
    assert matches_target_scope(
        {"scope": "branch", "ids": [str(br_a)]},
        legal_entity_id=ent_a,
        branch_id=br_a,
        dept_id=dept_eng,
    )
    assert not matches_target_scope(
        {"scope": "branch", "ids": [str(br_b)]},
        legal_entity_id=ent_a,
        branch_id=br_a,
        dept_id=dept_eng,
    )
    assert not matches_target_scope(
        {"scope": "dept", "ids": [str(dept_sales)]},
        legal_entity_id=ent_a,
        branch_id=br_a,
        dept_id=dept_eng,
    )


def test_exit_notice_lwd_and_gratuity_service_tenure() -> None:
    assert calculate_notice_lwd(date(2026, 12, 1), 30) == date(2026, 12, 31)
    assert calculate_notice_lwd(date(2026, 12, 1), 0) == date(2026, 12, 1)

    # Exact 4 years 7 months (eligible for Gratuity 5-year round-up rule)
    yrs, mos = calculate_service_tenure(date(2022, 5, 1), date(2026, 12, 15))
    assert (yrs, mos) == (4, 7)

    # Day-of-month boundary (Dec 10 vs May 15 -> 4y 6m, not 4y 7m)
    yrs2, mos2 = calculate_service_tenure(date(2022, 5, 15), date(2026, 12, 10))
    assert (yrs2, mos2) == (4, 6)


def test_report_catalog_rbac_hides_payroll_from_company_admin_and_renders_csv() -> None:
    templates = {t.code: t for t in DEFAULT_ROLE_TEMPLATES}

    admin = templates["company_admin"]
    admin_reports = {
        r.code
        for r in filter_catalog_for_actor(
            permissions=set(admin.permissions),
            sensitive_flags=set(admin.sensitive_flags),
        )
    }
    assert "headcount_workforce" in admin_reports
    assert "payroll_cost_register" not in admin_reports
    assert "statutory_summary" not in admin_reports

    payroll_admin = templates["payroll_admin"]
    payroll_reports = {
        r.code
        for r in filter_catalog_for_actor(
            permissions=set(payroll_admin.permissions),
            sensitive_flags=set(payroll_admin.sensitive_flags),
        )
    }
    assert "payroll_cost_register" in payroll_reports
    assert "statutory_summary" in payroll_reports

    sample = ReportDataResponse(
        code="headcount_workforce",
        name="Headcount",
        columns=["emp_code", "full_name", "status"],
        rows=[{"emp_code": "EMP-0001", "full_name": "Priya Nair", "status": "active"}],
        total_rows=1,
        generated_at=datetime.now(UTC),
    )
    csv_out = render_report_csv(sample)
    assert csv_out.splitlines() == ["Employee Code,Employee Name,Status", "EMP-0001,Priya Nair,Active"]
