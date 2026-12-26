"""TCP 连通性探测历史模型。"""

from django.db import models
from django.utils import timezone


class ProbeStatus(models.TextChoices):
    PENDING = "pending", "等待探测"
    SUCCESS = "success", "连接成功"
    FAILED = "failed", "连接失败"


class ProbeTrigger(models.TextChoices):
    MANUAL = "manual", "手动触发"
    SCHEDULED = "scheduled", "定时触发"


class ConnectivityCheck(models.Model):
    instance = models.ForeignKey(
        "instances.DatabaseInstance",
        on_delete=models.CASCADE,
        related_name="connectivity_checks",
        verbose_name="数据库实例",
    )
    status = models.CharField(
        "探测结果", max_length=16, choices=ProbeStatus.choices, default=ProbeStatus.PENDING
    )
    latency_ms = models.FloatField("TCP 握手耗时（毫秒）", null=True, blank=True)
    resolved_ip = models.GenericIPAddressField("实际探测的 IP", null=True, blank=True)
    error_message = models.TextField("失败原因", blank=True, default="")
    trigger_type = models.CharField(
        "触发方式", max_length=16, choices=ProbeTrigger.choices, default=ProbeTrigger.MANUAL
    )
    task_id = models.CharField("Celery 任务 ID", max_length=128, blank=True, default="")
    started_at = models.DateTimeField("开始时间", default=timezone.now)
    finished_at = models.DateTimeField("完成时间", null=True, blank=True)

    class Meta:
        db_table = "connectivity_check"
        verbose_name = "TCP 连通性探测记录"
        verbose_name_plural = "TCP 连通性探测记录"
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["instance", "started_at"], name="idx_probe_instance_start"),
            models.Index(fields=["status"], name="idx_probe_status"),
        ]

    def __str__(self) -> str:
        return f"{self.instance.name} {self.status}"
