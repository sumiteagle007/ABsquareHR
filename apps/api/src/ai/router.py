"""FastAPI router for Version 2 AI HR Co-Pilot & Conversational Analytics (ST-806)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.ai import service
from src.ai.schemas import (
    AiAskRequest,
    AiAskResponse,
    AiConversationItem,
    AiDraftDecisionRequest,
    AiDraftResponse,
    AiMessageItem,
    ConversationalAnalyticsRequest,
    ConversationalAnalyticsResponse,
)
from src.core.database import TenantContext
from src.identity.dependencies import get_tenant_db, require_permission

router = APIRouter(prefix="/ai", tags=["AI HR Co-Pilot & Conversational Analytics (Version 2)"])


@router.get("/prompts", response_model=list[str])
async def get_role_suggested_prompts(
    ctx: TenantContext = Depends(require_permission("ai.copilot.use")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[str]:
    return await service.get_suggested_prompts(session, ctx)


@router.get("/conversations", response_model=list[AiConversationItem])
async def get_my_ai_conversations(
    ctx: TenantContext = Depends(require_permission("ai.copilot.use")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[AiConversationItem]:
    return await service.list_conversations(session, ctx)


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=list[AiMessageItem],
)
async def get_conversation_thread(
    conversation_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission("ai.copilot.use")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[AiMessageItem]:
    return await service.list_conversation_messages(session, ctx, conversation_id)


@router.post(
    "/copilot/ask",
    response_model=AiAskResponse,
    status_code=status.HTTP_201_CREATED,
)
async def ask_hr_copilot(
    payload: AiAskRequest,
    ctx: TenantContext = Depends(require_permission("ai.copilot.use")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> AiAskResponse:
    return await service.ask_copilot(session, ctx, payload)


@router.get("/drafts", response_model=list[AiDraftResponse])
async def get_ai_drafts(
    ctx: TenantContext = Depends(require_permission("ai.draft.confirm")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> list[AiDraftResponse]:
    return await service.list_pending_drafts(session, ctx)


@router.post("/drafts/{draft_id}/decision", response_model=AiDraftResponse)
async def confirm_or_discard_ai_draft(
    draft_id: uuid.UUID,
    payload: AiDraftDecisionRequest,
    ctx: TenantContext = Depends(require_permission("ai.draft.confirm")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> AiDraftResponse:
    return await service.decide_draft_proposal(session, ctx, draft_id, payload)


@router.post("/analytics/query", response_model=ConversationalAnalyticsResponse)
async def query_conversational_analytics(
    payload: ConversationalAnalyticsRequest,
    ctx: TenantContext = Depends(require_permission("ai.analytics.query")),
    session: AsyncSession = Depends(get_tenant_db, scope="function"),
) -> ConversationalAnalyticsResponse:
    return await service.run_conversational_analytics(session, ctx, payload)
