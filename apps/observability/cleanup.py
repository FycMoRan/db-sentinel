"""可观测性日志的保留策略与清理服务。

请求日志是高频写入数据，如果无限保留会持续膨胀。默认保留 30 天，每天 03:30
由 Celery Beat 清理；清理按批删除，避免一次性删除大量行导致长事务与锁争用。
"""

from __future__ import annotations

import logging
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from apps.observability.models import RequestLog
from common.locks import get_lock

logger = logging.getLogger("db_sentinel")


def cleanup_expired_request_logs(
    retention_days: int | None = None,
    batch_size: int | None = None,
    dry_run: bool = False,
) -> dict:
    if retention_days is None:
        retention_days = settings.REQUEST_LOG_RETENTION_DAYS
    retention_days = int(retention_days)
    if retention_days <= 0:
        return {
            "status": "skipped",
            "reason": "REQUEST_LOG_RETENTION_DAYS <= 0，已关闭请求日志自动清理。",
            "retention_days": retention_days,
            "deleted": 0,
        }

    batch_size = int(batch_size if batch_size is not None else settings.REQUEST_LOG_CLEANUP_BATCH_SIZE)
    batch_size = max(1, batch_size)
    cutoff = timezone.now() - timedelta(days=retention_days)
    queryset = RequestLog.objects.filter(created_at__lt=cutoff)

    if dry_run:
        matched = queryset.count()
        return {
            "status": "dry_run",
            "retention_days": retention_days,
            "cutoff": cutoff.isoformat(),
            "would_delete": matched,
            "deleted": 0,
        }

    lock = get_lock(
        "request-log-cleanup",
        ttl=settings.REQUEST_LOG_CLEANUP_LOCK_TTL_SECONDS,
    )
    try:
        acquired = lock.acquire()
    except Exception:  # noqa: BLE001
        logger.exception("request log cleanup lock failed")
        return {
            "status": "lock_unavailable",
            "retention_days": retention_days,
            "deleted": 0,
        }
    if not acquired:
        return {
            "status": "skipped",
            "reason": "已有请求日志清理任务在执行。",
            "retention_days": retention_days,
            "deleted": 0,
        }

    try:
        deleted = 0
        batches = 0
        while True:
            ids = list(
                queryset.order_by("id").values_list("id", flat=True)[:batch_size]
            )
            if not ids:
                break
            deleted_count, _ = RequestLog.objects.filter(pk__in=ids).delete()
            deleted += deleted_count
            batches += 1
        logger.info(
            "request log cleanup: deleted=%d batches=%d cutoff=%s",
            deleted,
            batches,
            cutoff.isoformat(),
        )
        return {
            "status": "success",
            "retention_days": retention_days,
            "cutoff": cutoff.isoformat(),
            "deleted": deleted,
            "batches": batches,
        }
    finally:
        lock.release()
