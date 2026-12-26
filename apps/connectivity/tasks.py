"""连通性探测异步任务。"""

from __future__ import annotations

import logging

from celery import shared_task
from django.utils import timezone

from apps.connectivity.models import ConnectivityCheck, ProbeStatus, ProbeTrigger
from apps.connectivity.services import run_connectivity_check

logger = logging.getLogger("db_sentinel")


@shared_task(name="apps.connectivity.tasks.run_connectivity_check_task")
def run_connectivity_check_task(check_id: int) -> dict:
    return run_connectivity_check(check_id)


@shared_task(name="apps.connectivity.tasks.scheduled_connectivity_checks")
def scheduled_connectivity_checks() -> dict:
    """每小时整点：为每个启用实例创建一条探测记录并异步探测。"""
    from apps.instances.models import DatabaseInstance

    instances = DatabaseInstance.objects.filter(is_deleted=False, is_active=True).order_by("id")
    created = 0
    failed_to_dispatch = 0
    for instance in instances:
        check = ConnectivityCheck.objects.create(
            instance=instance,
            status=ProbeStatus.PENDING,
            trigger_type=ProbeTrigger.SCHEDULED,
            started_at=timezone.now(),
        )
        try:
            task = run_connectivity_check_task.delay(check.pk)
            check.task_id = task.id or ""
            check.save(update_fields=["task_id"])
            created += 1
        except Exception:  # noqa: BLE001
            failed_to_dispatch += 1
            check.status = ProbeStatus.FAILED
            check.error_message = "任务队列不可用，未能提交探测。"
            check.finished_at = timezone.now()
            check.save(update_fields=["status", "error_message", "finished_at"])
            logger.exception("failed to dispatch scheduled probe for instance %s", instance.pk)
    return {"dispatched": created, "failed_to_dispatch": failed_to_dispatch}
