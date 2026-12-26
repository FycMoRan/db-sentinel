"""系统评测 Celery 任务。"""

from __future__ import annotations

import logging

from celery import shared_task

from apps.evaluations.models import EvaluationTrigger
from apps.evaluations.services import (
    EvaluationLocked,
    run_evaluation,
    send_task_failure_alert,
)

logger = logging.getLogger("db_sentinel")


@shared_task(name="apps.evaluations.tasks.run_hourly_evaluation")
def run_hourly_evaluation() -> dict:
    """每小时执行一次系统评测；存在异常时邮件通知。"""
    try:
        run = run_evaluation(trigger_type=EvaluationTrigger.SCHEDULED)
    except EvaluationLocked as exc:
        logger.info("evaluation skipped: %s", exc)
        return {"status": "skipped", "reason": str(exc)}
    except Exception as exc:  # noqa: BLE001
        logger.exception("hourly evaluation failed")
        send_task_failure_alert(exc)
        raise

    logger.info(
        "hourly evaluation #%s finished: failed=%d/%d email=%s",
        run.pk,
        run.failed_checks,
        run.total_checks,
        run.email_status,
    )
    return {
        "status": "success",
        "run_id": run.pk,
        "failed_checks": run.failed_checks,
        "total_checks": run.total_checks,
        "email_status": run.email_status,
    }
