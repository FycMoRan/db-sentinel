"""每日实例统计快照。

统计口径：
- 实例数量（instance_count）统计所有未软删除的实例，包含停用实例，体现资产总量；
- 活跃实例数量（active_instance_count）只统计 is_active=True 且未软删除的实例；
- 每个集群每天唯一一条，集群通过外键关联到部门，因此天然满足“部门 + 集群”维度。
"""

from django.db import models


class DailyInstanceStatistic(models.Model):
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.PROTECT,
        related_name="daily_statistics",
        verbose_name="部门",
    )
    cluster = models.ForeignKey(
        "clusters.Cluster",
        on_delete=models.PROTECT,
        related_name="daily_statistics",
        verbose_name="集群",
    )
    statistic_date = models.DateField("统计日期")
    instance_count = models.PositiveIntegerField("实例总数")
    active_instance_count = models.PositiveIntegerField("启用实例数", default=0)
    created_at = models.DateTimeField("生成时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "daily_instance_statistic"
        verbose_name = "每日实例统计"
        verbose_name_plural = "每日实例统计"
        ordering = ["-statistic_date", "department_id", "cluster_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cluster", "statistic_date"],
                name="uq_stat_cluster_date",
            ),
        ]
        indexes = [
            models.Index(fields=["statistic_date", "department"], name="idx_stat_date_dept"),
        ]

    def __str__(self) -> str:
        return f"{self.statistic_date} {self.cluster.name}: {self.instance_count}"
