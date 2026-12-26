"""ABsquareHR FastAPI Application Entrypoint (OpenAPI 3.1)."""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from src.ai.router import router as ai_router
from src.attendance.router import router as attendance_router
from src.builders.router import router as builders_router
from src.core.client_ip import extract_client_ip
from src.core.config import settings
from src.core.database import get_session_factory
from src.core.exceptions import register_exception_handlers
from src.core.redis import get_auth_store, get_redis_client
from src.employees.router import router as employees_router
from src.ess.router import router as ess_router
from src.exits.router import router as exits_router
from src.expenses.router import router as expenses_router
from src.identity.router import router as identity_router
from src.integrations.router import router as integrations_router
from src.leave.router import router as leave_router
from src.notifications.router import router as notifications_router
from src.onboarding.router import router as onboarding_router
from src.org.router import router as org_router
from src.payroll.router import router as payroll_router
from src.performance.router import router as performance_router
from src.platform.router import router as platform_router
from src.production.router import router as production_router
from src.recruitment.router import router as recruitment_router
from src.reports.router import router as reports_router
from src.workflows.router import router as workflows_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Provision the founder console account when the database is reachable."""
    try:
        factory = get_session_factory()
        async with factory() as session:
            async with session.begin():
                bind = session.get_bind()
                if bind.dialect.name == "postgresql":
                    await session.execute(
                        text("SELECT set_config('app.identity_auth_lookup', 'on', true)")
                    )
                from src.platform.console import ensure_platform_founder

                await ensure_platform_founder(session)
    except Exception:
        if settings.app_env.strip().lower() not in {"development", "dev", "test", "local"}:
            raise
        import logging

        logging.getLogger(__name__).exception("Platform founder bootstrap skipped.")
    yield


def create_app() -> FastAPI:
    """Construct and configure the ABsquareHR FastAPI modular monolith."""
    docs_enabled = settings.app_env.strip().lower() in {"development", "dev", "test", "local"}
    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Commercial Multi-Tenant SaaS HRMS for SMEs.",
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
        lifespan=lifespan,
    )
    app.openapi_version = "3.1.0"

    @app.middleware("http")
    async def attach_request_id(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        request.state.request_id = req_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = req_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
        return response

    @app.middleware("http")
    async def rate_limit_requests(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        if request.url.path in {"/health"}:
            return await call_next(request)
        client_ip = extract_client_ip(request)
        store = get_auth_store()
        try:
            count = await store.record_failed_attempt("global", client_ip, ttl_seconds=60)
        except Exception:
            strict = settings.app_env.strip().lower() not in {"development", "dev", "test", "local"}
            if strict and (
                request.url.path.startswith("/api/v1/auth")
                or request.url.path.startswith("/api/v1/platform/auth")
                or request.url.path.endswith("/signup")
            ):
                return Response(
                    content='{"code":"RATE_LIMIT_UNAVAILABLE","message":"Request throttling is unavailable."}',
                    status_code=503,
                    media_type="application/json",
                )
            return await call_next(request)
        path = request.url.path
        if (
            path.startswith("/api/v1/auth")
            or path.startswith("/api/v1/platform/auth")
            or path.endswith("/signup")
        ):
            limit = 120
        elif "/public/" in path:
            limit = 60
        else:
            limit = 600
        if count > limit:
            return Response(
                content='{"code":"RATE_LIMITED","message":"Too many requests. Please wait and try again."}',
                status_code=429,
                media_type="application/json",
                headers={"Retry-After": "60"},
            )
        return await call_next(request)

    # CORS must wrap rate-limit and header middleware so 429/503 responses
    # still include Access-Control-Allow-Origin for credentialed browser calls.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    @app.get("/health", tags=["Health"])
    async def health() -> Response:
        try:
            factory = get_session_factory()
            async with factory() as session:
                await session.execute(text("SELECT 1"))
            redis_client = get_redis_client()
            pong = redis_client.ping()
            if hasattr(pong, "__await__"):
                await pong
        except Exception:
            if settings.app_env.strip().lower() not in {"development", "dev", "test", "local"}:
                return Response(
                    content='{"status":"unavailable"}',
                    status_code=503,
                    media_type="application/json",
                )
        return Response(
            content=f'{{"status":"ok","service":"{settings.app_name}"}}',
            media_type="application/json",
        )

    app.include_router(identity_router, prefix=settings.api_v1_prefix)
    app.include_router(platform_router, prefix=settings.api_v1_prefix)
    app.include_router(org_router, prefix=settings.api_v1_prefix)
    app.include_router(employees_router, prefix=settings.api_v1_prefix)
    app.include_router(workflows_router, prefix=settings.api_v1_prefix)
    app.include_router(attendance_router, prefix=settings.api_v1_prefix)
    app.include_router(leave_router, prefix=settings.api_v1_prefix)
    app.include_router(payroll_router, prefix=settings.api_v1_prefix)
    app.include_router(ess_router, prefix=settings.api_v1_prefix)
    app.include_router(exits_router, prefix=settings.api_v1_prefix)
    app.include_router(expenses_router, prefix=settings.api_v1_prefix)
    app.include_router(onboarding_router, prefix=settings.api_v1_prefix)
    app.include_router(builders_router, prefix=settings.api_v1_prefix)
    app.include_router(recruitment_router, prefix=settings.api_v1_prefix)
    app.include_router(performance_router, prefix=settings.api_v1_prefix)
    app.include_router(ai_router, prefix=settings.api_v1_prefix)
    app.include_router(integrations_router, prefix=settings.api_v1_prefix)
    app.include_router(notifications_router, prefix=settings.api_v1_prefix)
    app.include_router(reports_router, prefix=settings.api_v1_prefix)
    app.include_router(production_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
