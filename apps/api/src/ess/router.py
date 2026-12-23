"""FastAPI router for ESS Portal, Profile Updates, Directory, Announcements, Policies & HR Queries."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.database import TenantContext
from src.ess import service
from src.ess.schemas import (
    AnnouncementCreateRequest,
    AnnouncementResponse,
    DirectoryMemberResponse,
    DpdpConsentCreateRequest,
    DpdpConsentResponse,
    HrQueryCreateRequest,
    HrQueryReplyRequest,
    HrQueryResponse,
    HrQueryStatusUpdateRequest,
    InstantProfileUpdateRequest,
    MyRequestTimelineItem,
    PolicyAckComplianceResponse,
    PolicyCreateRequest,
    PolicyResponse,
    ProfileChangeCreateRequest,
    ProfileChangeResponse,
    ProfileChangeReviewRequest,
)
from src.identity.dependencies import get_current_context, get_tenant_db, require_permission

router = APIRouter(prefix="/ess", tags=["ESS & Employee Engagement"])


@router.patch("/my-profile/instant")
async def update_my_profile_instant(
    payload: InstantProfileUpdateRequest,
    ctx: TenantContext = Depends(require_permission("emp.edit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> dict[str, str]:
    return await service.apply_instant_profile_update(session, ctx, payload)


@router.get("/profile-change-requests", response_model=list[ProfileChangeResponse])
async def get_profile_change_requests(
    ctx: TenantContext = Depends(require_permission("emp.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[ProfileChangeResponse]:
    return await service.list_profile_change_requests(session, ctx)


@router.post(
    "/profile-change-requests",
    response_model=ProfileChangeResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_profile_change_request(
    payload: ProfileChangeCreateRequest,
    ctx: TenantContext = Depends(require_permission("emp.edit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ProfileChangeResponse:
    return await service.submit_profile_change_request(session, ctx, payload)


@router.post("/profile-change-requests/{request_id}/review", response_model=ProfileChangeResponse)
async def review_profile_change(
    request_id: uuid.UUID,
    payload: ProfileChangeReviewRequest,
    ctx: TenantContext = Depends(require_permission("emp.approve")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ProfileChangeResponse:
    return await service.review_profile_change_request(session, ctx, request_id, payload)


@router.get("/my-requests", response_model=list[MyRequestTimelineItem])
async def get_my_requests(
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[MyRequestTimelineItem]:
    return await service.list_my_requests(session, ctx)


@router.get("/directory", response_model=list[DirectoryMemberResponse])
async def get_directory(
    search: str | None = Query(default=None),
    ctx: TenantContext = Depends(require_permission("org.view")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[DirectoryMemberResponse]:
    return await service.list_privacy_safe_directory(session, ctx, search=search)


@router.get("/announcements", response_model=list[AnnouncementResponse])
async def get_announcements(
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[AnnouncementResponse]:
    return await service.list_announcements(session, ctx)


@router.post(
    "/announcements",
    response_model=AnnouncementResponse,
    status_code=status.HTTP_201_CREATED,
)
async def publish_announcement(
    payload: AnnouncementCreateRequest,
    ctx: TenantContext = Depends(require_permission("org.edit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> AnnouncementResponse:
    return await service.create_announcement(session, ctx, payload)


@router.get("/policies", response_model=list[PolicyResponse])
async def get_policies(
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[PolicyResponse]:
    return await service.list_policies(session, ctx)


@router.post("/policies", response_model=PolicyResponse, status_code=status.HTTP_201_CREATED)
async def create_policy(
    payload: PolicyCreateRequest,
    ctx: TenantContext = Depends(require_permission("org.edit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PolicyResponse:
    return await service.create_policy(session, ctx, payload)


@router.post("/policies/{policy_id}/acknowledge", response_model=PolicyResponse)
async def acknowledge_policy_doc(
    policy_id: uuid.UUID,
    request: Request,
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PolicyResponse:
    ip = request.client.host if request.client else None
    return await service.acknowledge_policy(session, ctx, policy_id, ip)


@router.get("/policies/{policy_id}/acknowledgments", response_model=PolicyAckComplianceResponse)
async def get_policy_ack_report(
    policy_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("emp.edit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> PolicyAckComplianceResponse:
    return await service.get_policy_ack_compliance(session, ctx, policy_id)


@router.get("/consents", response_model=list[DpdpConsentResponse])
async def get_my_consents(
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[DpdpConsentResponse]:
    return await service.list_my_dpdp_consents(session, ctx)


@router.post("/consents", response_model=DpdpConsentResponse, status_code=status.HTTP_201_CREATED)
async def post_my_consent(
    payload: DpdpConsentCreateRequest,
    request: Request,
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> DpdpConsentResponse:
    client_ip = request.client.host if request.client else None
    return await service.record_my_dpdp_consent(
        session, ctx, payload, ip_address=client_ip
    )


@router.get("/queries", response_model=list[HrQueryResponse])
async def get_hr_queries(
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[HrQueryResponse]:
    return await service.list_hr_queries(session, ctx)


@router.post("/queries", response_model=HrQueryResponse, status_code=status.HTTP_201_CREATED)
async def create_hr_query(
    payload: HrQueryCreateRequest,
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> HrQueryResponse:
    return await service.create_hr_query(session, ctx, payload)


@router.post("/queries/{query_id}/reply", response_model=HrQueryResponse)
async def reply_hr_query(
    query_id: uuid.UUID,
    payload: HrQueryReplyRequest,
    ctx: TenantContext = Depends(get_current_context),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> HrQueryResponse:
    return await service.reply_to_hr_query(session, ctx, query_id, payload)


@router.patch("/queries/{query_id}/status", response_model=HrQueryResponse)
async def update_query_status(
    query_id: uuid.UUID,
    payload: HrQueryStatusUpdateRequest,
    ctx: TenantContext = Depends(require_permission("emp.edit")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> HrQueryResponse:
    return await service.update_hr_query_status(session, ctx, query_id, payload)
