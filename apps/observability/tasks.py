"""可观测性相关的 Celery 任务。"""

from __future__ import annotations

from celery import shared_task

from apps.observability.cleanup import cleanup_expired_request_logs


@shared_task(name="apps.observability.tasks.cleanup_request_logs")
def cleanup_request_logs(retention_days: int | None = None) -> dict:
    """每天 03:30 清理超过保留期的请求耗时日志。"""
    return cleanup_expired_request_logs(retention_days=retention_days)
