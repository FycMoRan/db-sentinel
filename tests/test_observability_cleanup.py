"""请求日志保留策略、清理任务与命令测试。"""

from __future__ import annotations

from datetime import timedelta
from io import StringIO

import pytest
from django.conf import settings
from django.core.management import call_command
from django.utils import timezone

from apps.observability.cleanup import cleanup_expired_request_logs
from apps.observability.models import RequestLog
from apps.observability.tasks import cleanup_request_logs
from common.locks import LocalLock

pytestmark = pytest.mark.django_db


def _request_log(age_days: float, path: str) -> RequestLog:
    log = RequestLog.objects.create(
        method="GET",
        path=path,
        status_code=200,
        duration_ms=1.23,
    )
    RequestLog.objects.filter(pk=log.pk).update(
        created_at=timezone.now() - timedelta(days=age_days)
    )
    return log


def test_cleanup_deletes_only_logs_older_than_retention_in_batches():
    old_1 = _request_log(40, "/api/old-1")
    old_2 = _request_log(35, "/api/old-2")
    recent = _request_log(2, "/api/recent")

    result = cleanup_expired_request_logs(retention_days=30, batch_size=1)
    assert result["status"] == "success"
    assert result["deleted"] == 2
    assert result["batches"] == 2
    assert not RequestLog.objects.filter(pk__in=[old_1.pk, old_2.pk]).exists()
    assert RequestLog.objects.filter(pk=recent.pk).exists()


def test_cleanup_dry_run_and_disabled_retention():
    old = _request_log(40, "/api/old")
    dry = cleanup_expired_request_logs(retention_days=30, dry_run=True)
    assert dry["status"] == "dry_run"
    assert dry["would_delete"] == 1
    assert RequestLog.objects.filter(pk=old.pk).exists()

    disabled = cleanup_expired_request_logs(retention_days=0)
    assert disabled["status"] == "skipped"
    assert RequestLog.objects.filter(pk=old.pk).exists()


def test_cleanup_lock_contention_skips():
    old = _request_log(40, "/api/old")
    lock = LocalLock("request-log-cleanup", ttl=60)
    assert lock.acquire() is True
    try:
        result = cleanup_expired_request_logs(retention_days=30)
        assert result["status"] == "skipped"
        assert RequestLog.objects.filter(pk=old.pk).exists()
    finally:
        lock.release()


def test_cleanup_task_and_command():
    old = _request_log(40, "/api/old")
    result = cleanup_request_logs.delay(retention_days=30).get()
    assert result["deleted"] == 1
    assert not RequestLog.objects.filter(pk=old.pk).exists()

    old_2 = _request_log(40, "/api/old-2")
    output = StringIO()
    call_command("prune_request_logs", "--days", "30", "--batch-size", "2", stdout=output)
    assert "清理完成" in output.getvalue()
    assert not RequestLog.objects.filter(pk=old_2.pk).exists()


def test_cleanup_beat_schedule():
    schedule = settings.CELERY_BEAT_SCHEDULE["cleanup-request-logs"]
    assert schedule["task"] == "apps.observability.tasks.cleanup_request_logs"
    assert schedule["schedule"].hour == {3}
    assert schedule["schedule"].minute == {30}
