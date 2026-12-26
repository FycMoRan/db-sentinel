"""密码轮换异步任务与 Celery Beat 定时入口。"""

from __future__ import annotations

import logging

from celery import shared_task
from django.db.models import Q
from django.utils import timezone

from apps.credentials.models import CredentialStatus, InstanceCredential, RotationTrigger
from apps.credentials.rotation import current_rotation_window, rotate_credential
from common.locks import get_lock

logger = logging.getLogger("db_sentinel")


@shared_task(
    bind=True,
    name="apps.credentials.tasks.rotate_credential_task",
    acks_late=False,
)
def rotate_credential_task(
    self,
    credential_id: int,
    trigger_type: str = RotationTrigger.MANUAL,
    triggered_by_id: int | None = None,
) -> dict:
    """Worker 执行单个凭证轮换；triggered_by_id 用于追溯手动触发的操作人。"""
    triggered_by = None
    if triggered_by_id:
        from apps.accounts.models import User

        triggered_by = User.objects.filter(pk=triggered_by_id).first()
    return rotate_credential(
        credential_id,
        trigger_type=trigger_type,
        task_id=self.request.id or "",
        triggered_by=triggered_by,
    )


@shared_task(name="apps.credentials.tasks.rotate_all_passwords")
def rotate_all_passwords() -> dict:
    """每 12 小时固定窗口执行：轮换所有启用实例的已登记凭证。

    Beat 在 00:00 和 12:00 触发。选择 ACTIVE/PENDING/FAILED 的凭证：
    - CHANGING/VERIFYING 表示上一轮尚未结束，避免并发覆盖；
    - RECONCILIATION_REQUIRED 需要人工核对；
    - DISABLED 不再自动轮换。
    """
    # 同一 12 小时窗口内的幂等保护：已经成功轮换的凭证不再派发。
    # rotate_credential 内部还会基于 trigger_type=scheduled 再做一次同样的检查，
    # 覆盖“父任务重复投递 / 拿到锁的先后顺序”等竞态。
    window_start = current_rotation_window()
    candidates = (
        InstanceCredential.objects.select_related(
            "instance", "instance__cluster", "instance__cluster__department"
        )
        .filter(
            instance__is_deleted=False,
            instance__is_active=True,
            instance__rotation_enabled=True,
            status__in=[
                CredentialStatus.ACTIVE,
                CredentialStatus.PENDING,
                CredentialStatus.FAILED,
            ],
        )
        .filter(Q(rotated_at__isnull=True) | Q(rotated_at__lt=window_start))
        .order_by("id")
    )

    summary = _dispatch_scheduled_rotations(candidates)
    logger.info(
        "scheduled password rotation: dispatched=%d failed=%d",
        summary["dispatched"],
        summary["failed_to_dispatch"],
    )
    return summary


@shared_task(name="apps.credentials.tasks.rotate_due_passwords")
def rotate_due_passwords() -> dict:
    """每 10 分钟执行的安全网：补发错过 00:00/12:00 窗口的到期凭证。

    设计取舍：
    - 只处理 ACTIVE / PENDING，不包含 FAILED，避免目标库故障时每 10 分钟反复
      失败重试（FAILED 仍由 00:00/12:00 的固定窗口任务重试）；
    - 只处理 next_rotation_at 已到期的凭证；成功轮换后会写入下一个 00:00/12:00
      边界，因此正常情况下该任务不会重复轮换；
    - 子任务仍走完整的锁、窗口幂等和状态机，即使与 Beat 主任务并发也安全。
    """
    lock = get_lock("credential-overdue-sweep", ttl=120)
    try:
        acquired = lock.acquire()
    except Exception:  # noqa: BLE001
        logger.exception("credential overdue sweep lock failed")
        return {"status": "lock_unavailable", "dispatched": 0, "failed_to_dispatch": 0}
    if not acquired:
        return {"status": "skipped", "dispatched": 0, "failed_to_dispatch": 0}

    try:
        now = timezone.now()
        candidates = (
            InstanceCredential.objects.select_related(
                "instance", "instance__cluster", "instance__cluster__department"
            )
            .filter(
                instance__is_deleted=False,
                instance__is_active=True,
                instance__rotation_enabled=True,
                status__in=[CredentialStatus.ACTIVE, CredentialStatus.PENDING],
                next_rotation_at__isnull=False,
                next_rotation_at__lte=now,
            )
            .order_by("id")
        )
        summary = _dispatch_scheduled_rotations(candidates)
        logger.info(
            "overdue password sweep: dispatched=%d failed=%d",
            summary["dispatched"],
            summary["failed_to_dispatch"],
        )
        return summary
    finally:
        lock.release()


def _dispatch_scheduled_rotations(candidates) -> dict:
    dispatched = 0
    failed_to_dispatch = 0
    for credential in candidates:
        try:
            rotate_credential_task.delay(
                credential.pk, trigger_type=RotationTrigger.SCHEDULED
            )
            dispatched += 1
        except Exception:  # noqa: BLE001 - broker 暂时不可用不应中断其余凭证
            failed_to_dispatch += 1
            logger.exception("failed to dispatch rotation for credential %s", credential.pk)
    return {
        "status": "success",
        "dispatched": dispatched,
        "failed_to_dispatch": failed_to_dispatch,
        "timestamp": timezone.now().isoformat(),
    }
