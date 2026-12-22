"""Branch office coordinates are required when a location is saved."""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from src.org.schemas import BranchCreateRequest, BranchLocationUpdateRequest


def test_branch_create_requires_coordinates_and_defaults_radius_to_100m() -> None:
    created = BranchCreateRequest(
        name="Bengaluru HQ",
        state_code="KA",
        lat=Decimal("12.971599"),
        lng=Decimal("77.594566"),
    )
    assert created.geofence_radius_m == 100

    with pytest.raises(ValidationError):
        BranchCreateRequest(name="Bengaluru HQ", state_code="KA")  # type: ignore[call-arg]


def test_branch_location_rejects_out_of_range_coordinates() -> None:
    with pytest.raises(ValidationError):
        BranchLocationUpdateRequest(
            lat=Decimal("91"),
            lng=Decimal("77.594566"),
            geofence_radius_m=100,
        )
    with pytest.raises(ValidationError):
        BranchLocationUpdateRequest(
            lat=Decimal("12.971599"),
            lng=Decimal("181"),
            geofence_radius_m=100,
        )
    with pytest.raises(ValidationError):
        BranchLocationUpdateRequest(
            lat=Decimal("12.971599"),
            lng=Decimal("77.594566"),
            geofence_radius_m=5,
        )
