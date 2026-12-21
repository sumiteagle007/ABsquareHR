"""LeaveLedgerService: Single ACID gatekeeper with SELECT ... FOR UPDATE & integrity checks."""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.exceptions import ConflictError
from src.leave.models import LeaveBalance, LeaveLedger


def compute_available_balance(balance: LeaveBalance) -> Decimal:
    """Net available leave days = opening + accrued - used - pending - encashed - lapsed."""
    return (
        balance.opening
        + balance.accrued
        - balance.used
        - balance.pending
        - balance.encashed
        - balance.lapsed
    )


def verify_ledger_integrity(
    *,
    opening: Decimal,
    ledger_deltas: list[Decimal],
    expected_available: Decimal,
) -> bool:
    """Nightly integrity check invariant: opening + SUM(ledger.delta_days) == available."""
    ledger_total = opening + sum(ledger_deltas, Decimal("0.00"))
    return ledger_total == expected_available


class LeaveLedgerService:
    """Sole authorized writer for leave_ledger and leave_balances (FOR UPDATE locked)."""

    @staticmethod
    async def get_or_create_balance_for_update(
        *,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        employee_id: uuid.UUID,
        leave_type_id: uuid.UUID,
        leave_year: int,
    ) -> LeaveBalance:
        bal = (
            await session.execute(
                select(LeaveBalance)
                .where(
                    LeaveBalance.tenant_id == tenant_id,
                    LeaveBalance.employee_id == employee_id,
                    LeaveBalance.leave_type_id == leave_type_id,
                    LeaveBalance.leave_year == leave_year,
                )
                .with_for_update()
            )
        ).scalar_one_or_none()

        if bal is None:
            bal = LeaveBalance(
                tenant_id=tenant_id,
                employee_id=employee_id,
                leave_type_id=leave_type_id,
                leave_year=leave_year,
                opening=Decimal("0.00"),
                accrued=Decimal("0.00"),
                used=Decimal("0.00"),
                pending=Decimal("0.00"),
                encashed=Decimal("0.00"),
                lapsed=Decimal("0.00"),
            )
            session.add(bal)
            await session.flush()
        return bal

    @staticmethod
    async def reserve_pending(
        *,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        employee_id: uuid.UUID,
        leave_type_id: uuid.UUID,
        leave_year: int,
        days: Decimal,
        is_paid: bool,
        request_id: uuid.UUID,
        reason: str,
    ) -> None:
        bal = await LeaveLedgerService.get_or_create_balance_for_update(
            session=session,
            tenant_id=tenant_id,
            employee_id=employee_id,
            leave_type_id=leave_type_id,
            leave_year=leave_year,
        )
        if is_paid and compute_available_balance(bal) < days:
            raise ConflictError(
                f"Insufficient leave balance ({compute_available_balance(bal)} available, {days} requested).",
                code="INSUFFICIENT_LEAVE_BALANCE",
            )

        session.add(
            LeaveLedger(
                tenant_id=tenant_id,
                employee_id=employee_id,
                leave_type_id=leave_type_id,
                leave_year=leave_year,
                idempotency_key=f"reserve:{request_id}",
                entry_type="reserve_pending",
                delta_days=-days,
                ref_id=request_id,
                reason=reason,
            )
        )
        bal.pending += days

    @staticmethod
    async def finalize_reserved(
        *,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        employee_id: uuid.UUID,
        leave_type_id: uuid.UUID,
        leave_year: int,
        days: Decimal,
        approved: bool,
        request_id: uuid.UUID,
    ) -> None:
        bal = await LeaveLedgerService.get_or_create_balance_for_update(
            session=session,
            tenant_id=tenant_id,
            employee_id=employee_id,
            leave_type_id=leave_type_id,
            leave_year=leave_year,
        )
        bal.pending = max(Decimal("0.00"), bal.pending - days)
        if approved:
            bal.used += days
            # Note: net available delta already occurred at reserve_pending; record audit marker 0.00
            session.add(
                LeaveLedger(
                    tenant_id=tenant_id,
                    employee_id=employee_id,
                    leave_type_id=leave_type_id,
                    leave_year=leave_year,
                    idempotency_key=f"approve:{request_id}",
                    entry_type="usage_confirmed",
                    delta_days=Decimal("0.00"),
                    ref_id=request_id,
                    reason="Leave request approved",
                )
            )
        else:
            session.add(
                LeaveLedger(
                    tenant_id=tenant_id,
                    employee_id=employee_id,
                    leave_type_id=leave_type_id,
                    leave_year=leave_year,
                    idempotency_key=f"reject:{request_id}",
                    entry_type="rejection_release",
                    delta_days=days,
                    ref_id=request_id,
                    reason="Leave request rejected — balance restored",
                )
            )

    @staticmethod
    async def cancel_leave(
        *,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        employee_id: uuid.UUID,
        leave_type_id: uuid.UUID,
        leave_year: int,
        days: Decimal,
        was_approved: bool,
        request_id: uuid.UUID,
    ) -> None:
        bal = await LeaveLedgerService.get_or_create_balance_for_update(
            session=session,
            tenant_id=tenant_id,
            employee_id=employee_id,
            leave_type_id=leave_type_id,
            leave_year=leave_year,
        )
        if was_approved:
            bal.used = max(Decimal("0.00"), bal.used - days)
        else:
            bal.pending = max(Decimal("0.00"), bal.pending - days)

        session.add(
            LeaveLedger(
                tenant_id=tenant_id,
                employee_id=employee_id,
                leave_type_id=leave_type_id,
                leave_year=leave_year,
                idempotency_key=f"cancel:{request_id}",
                entry_type="cancellation_credit",
                delta_days=days,
                ref_id=request_id,
                reason="Leave cancelled — balance restored",
            )
        )

    @staticmethod
    async def apply_hr_adjustment(
        *,
        session: AsyncSession,
        tenant_id: uuid.UUID,
        employee_id: uuid.UUID,
        leave_type_id: uuid.UUID,
        leave_year: int,
        delta_days: Decimal,
        reason: str,
        idempotency_key: str,
    ) -> LeaveBalance:
        bal = await LeaveLedgerService.get_or_create_balance_for_update(
            session=session,
            tenant_id=tenant_id,
            employee_id=employee_id,
            leave_type_id=leave_type_id,
            leave_year=leave_year,
        )
        session.add(
            LeaveLedger(
                tenant_id=tenant_id,
                employee_id=employee_id,
                leave_type_id=leave_type_id,
                leave_year=leave_year,
                idempotency_key=idempotency_key,
                entry_type="hr_adjustment",
                delta_days=delta_days,
                reason=reason,
            )
        )
        bal.accrued += delta_days
        return bal
