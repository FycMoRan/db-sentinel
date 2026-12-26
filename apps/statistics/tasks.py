"""每日资产统计定时任务。"""

from __future__ import annotations

from celery import shared_task

from apps.statistics.services import calculate_daily_statistics


@shared_task(name="apps.statistics.tasks.calculate_statistics")
def calculate_statistics(target_date: str | None = None) -> dict:
    """Celery Beat 每天 00:00 触发；target_date 可用于手动补算历史日期。"""
    return calculate_daily_statistics(target_date)
