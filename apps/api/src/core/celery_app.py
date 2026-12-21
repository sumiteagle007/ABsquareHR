"""Celery configuration with 4 isolated priority queues (BUG-012 / 01-system-architecture.md).

Isolated queues prevent a 1,000-row Excel import from starving monthly payroll or 9 AM alerts:
1. `critical_payroll` — Monthly payroll runs & statutory computation
2. `pdf_exports`      — 25-employee chunked AES-encrypted PDF payslips & statutory files
3. `notifications`    — In-app alerts, SES emails & nightly leave_ledger integrity Beat tasks
4. `bulk_imports`     — Bulk Excel employee & YTD validation/commit jobs
"""

from __future__ import annotations

from celery import Celery
from kombu import Queue

from src.core.config import settings

CELERY_QUEUE_NAMES: tuple[str, ...] = (
    "critical_payroll",
    "pdf_exports",
    "notifications",
    "bulk_imports",
)

celery_app = Celery(
    "karyahr",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery_app.conf.update(
    task_default_queue="notifications",
    task_queues=(
        Queue("critical_payroll"),
        Queue("pdf_exports"),
        Queue("notifications"),
        Queue("bulk_imports"),
    ),
    task_routes={
        "src.payroll.tasks.execute_payroll_run_task": {"queue": "critical_payroll"},
        "src.payroll.tasks.generate_payslip_chunk_task": {"queue": "pdf_exports"},
        "src.employees.tasks.*": {"queue": "bulk_imports"},
        "src.notifications.tasks.*": {"queue": "notifications"},
    },
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
)
