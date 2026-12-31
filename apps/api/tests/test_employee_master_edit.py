"""HR master-detail edits for an existing employee."""

from __future__ import annotations

import os
from datetime import date

import httpx
import pytest

API_BASE = os.environ.get("ABSQUAREHR_API_BASE", "http://127.0.0.1:18765")
REQUIRE_LIVE = os.environ.get("ABSQUAREHR_REQUIRE_LIVE", "").strip().lower() in {"1", "true", "yes"}


@pytest.fixture
def client() -> httpx.Client:
    with httpx.Client(base_url=API_BASE, timeout=20.0) as http:
        try:
            health = http.get("/health")
        except httpx.HTTPError as exc:
            if REQUIRE_LIVE:
                pytest.fail(f"ABsquareHR API is required for this run and is not reachable: {exc}")
            pytest.skip(f"ABsquareHR API is not reachable: {exc}")
        if health.status_code != 200:
            if REQUIRE_LIVE:
                pytest.fail("ABsquareHR API health check failed")
            pytest.skip("ABsquareHR API health check failed")
        yield http


def _login(client: httpx.Client, email: str) -> str:
    from tests.auth_helpers import login

    return login(client, email)


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _employee_by_email(client: httpx.Client, token: str, email: str) -> dict[str, object]:
    response = client.get("/api/v1/employees?page=1&page_size=50", headers=_auth(token))
    assert response.status_code == 200, response.text
    match = next(row for row in response.json()["items"] if row["work_email"] == email)
    detail = client.get(f"/api/v1/employees/{match['id']}", headers=_auth(token))
    assert detail.status_code == 200, detail.text
    return detail.json()


def test_hr_can_edit_employee_master_details_and_others_cannot(client: httpx.Client) -> None:
    hr = _login(client, "hr@acmeindia.in")
    employee = _employee_by_email(client, hr, "employee@acmeindia.in")
    designations = client.get("/api/v1/org/designations", headers=_auth(hr))
    assert designations.status_code == 200, designations.text
    current_designation = str(employee["designation_id"])
    alternate = next(
        row["id"] for row in designations.json() if str(row["id"]) != current_designation
    )
    original = {
        "first_name": employee["first_name"],
        "last_name": employee["last_name"],
        "phone": employee["phone"],
        "designation_id": current_designation,
        "branch_id": employee["branch_id"],
        "dept_id": employee["dept_id"],
        "manager_id": employee["manager_id"],
        "employment_type": employee["employment_type"],
        "status": employee["status"],
        "doj": employee["doj"],
        "probation_end_date": employee["probation_end_date"],
        "contract_end_date": employee["contract_end_date"],
        "dob": employee["dob"],
        "gender": employee["gender"],
        "employee_category": employee["employee_category"],
    }

    denied_employee = client.patch(
        f"/api/v1/employees/{employee['id']}",
        headers=_auth(_login(client, "employee@acmeindia.in")),
        json={"designation_id": alternate, "phone": "9999999999"},
    )
    assert denied_employee.status_code == 403, denied_employee.text

    denied_manager = client.patch(
        f"/api/v1/employees/{employee['id']}",
        headers=_auth(_login(client, "manager@acmeindia.in")),
        json={"designation_id": alternate},
    )
    assert denied_manager.status_code == 403, denied_manager.text

    updated = client.patch(
        f"/api/v1/employees/{employee['id']}",
        headers=_auth(hr),
        json={
            "phone": "9876500001",
            "gender": "female",
            "designation_id": alternate,
            "job_effective_from": date.today().isoformat(),
            "change_reason": "promotion",
        },
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["phone"] == "9876500001"
    assert body["gender"] == "female"
    assert str(body["designation_id"]) == str(alternate)
    assert body["job_history"][0]["designation_id"] == alternate or any(
        str(row["designation_id"]) == str(alternate) and row["effective_to"] is None
        for row in body["job_history"]
    )

    restored = client.patch(
        f"/api/v1/employees/{employee['id']}",
        headers=_auth(hr),
        json={
            **original,
            "job_effective_from": date.today().isoformat(),
            "change_reason": "restructure",
        },
    )
    assert restored.status_code == 200, restored.text
    assert str(restored.json()["designation_id"]) == current_designation
    assert restored.json()["phone"] == original["phone"]
