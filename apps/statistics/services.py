"""每日资产统计服务。

幂等性：
- 同一统计日期重新计算时，先在事务内删除该日期的旧快照，再一次性批量写入；
- 唯一约束 (cluster, statistic_date) 在数据库层兜底；
- 分布式锁阻止 Beat 重投或多实例部署时的并发重复计算。

统计口径：
- instance_count: 未软删除的实例总数（停用实例也作为资产计入）；
- active_instance_count: 未软删除且 is_active=True 的实例数；
- 没有实例的集群也会生成一条 0 值记录，便于资产报表完整展示。
"""

from __future__ import annotations

import logging
from datetime import date

from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from apps.clusters.models import Cluster
from apps.statistics.models import DailyInstanceStatistic
from common.locks import get_lock

logger = logging.getLogger("db_sentinel")


def calculate_daily_statistics(target_date: date | str | None = None) -> dict:
    if target_date is None:
        day = timezone.localdate()
    elif isinstance(target_date, str):
        day = date.fromisoformat(target_date)
    else:
        day = target_date

    lock = get_lock(f"daily-statistics:{day.isoformat()}")
    try:
        acquired = lock.acquire()
    except Exception:  # noqa: BLE001
        logger.exception("statistics lock failed for %s", day)
        return {"status": "lock_unavailable", "statistic_date": day.isoformat()}
    if not acquired:
        return {
            "status": "skipped",
            "statistic_date": day.isoformat(),
            "reason": "同一天的统计任务正在执行。",
        }

    try:
        clusters = (
            Cluster.objects.select_related("department")
            .annotate(
                instance_count=Count(
                    "instances", filter=Q(instances__is_deleted=False)
                ),
                active_instance_count=Count(
                    "instances",
                    filter=Q(instances__is_deleted=False, instances__is_active=True),
                ),
            )
            .order_by("id")
        )
        rows = [
            DailyInstanceStatistic(
                department=cluster.department,
                cluster=cluster,
                statistic_date=day,
                instance_count=cluster.instance_count,
                active_instance_count=cluster.active_instance_count,
            )
            for cluster in clusters
        ]

        with transaction.atomic():
            DailyInstanceStatistic.objects.filter(statistic_date=day).delete()
            DailyInstanceStatistic.objects.bulk_create(rows)

        total_instances = sum(row.instance_count for row in rows)
        total_active = sum(row.active_instance_count for row in rows)
        logger.info(
            "daily statistics %s generated: clusters=%d instances=%d",
            day,
            len(rows),
            total_instances,
        )
        return {
            "status": "success",
            "statistic_date": day.isoformat(),
            "records": len(rows),
            "instance_count": total_instances,
            "active_instance_count": total_active,
        }
    finally:
        lock.release()
