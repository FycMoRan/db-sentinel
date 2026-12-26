"""系统评测历史模型。

每次评测（定时或手动）保存一条 Run，每条检查保存一条 Result。
检查结果中的消息只包含已经脱敏的错误原因，不保存密码、Token 等敏感信息。
"""

from django.db import models
from django.utils import timezone


class EvaluationStatus(models.TextChoices):
    RUNNING = "running", "执行中"
    SUCCESS = "success", "正常"
    FAILED = "failed", "存在异常"


class EvaluationTrigger(models.TextChoices):
    SCHEDULED = "scheduled", "定时执行"
    MANUAL = "manual", "手动执行"


class EvaluationEmailStatus(models.TextChoices):
    NOT_REQUIRED = "not_required", "无需发送"
    NOT_CONFIGURED = "not_configured", "未配置邮箱"
    SENT = "sent", "已发送"
    FAILED = "failed", "发送失败"


class EvaluationRun(models.Model):
    started_at = models.DateTimeField("开始时间", default=timezone.now)
    finished_at = models.DateTimeField("完成时间", null=True, blank=True)
    status = models.CharField(
        "评测状态", max_length=16, choices=EvaluationStatus.choices, default=EvaluationStatus.RUNNING
    )
    trigger_type = models.CharField(
        "触发方式", max_length=16, choices=EvaluationTrigger.choices, default=EvaluationTrigger.SCHEDULED
    )
    triggered_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="触发人",
    )
    total_checks = models.PositiveIntegerField("检查总数", default=0)
    failed_checks = models.PositiveIntegerField("异常项数量", default=0)
    email_status = models.CharField(
        "邮件状态",
        max_length=20,
        choices=EvaluationEmailStatus.choices,
        default=EvaluationEmailStatus.NOT_REQUIRED,
    )
    email_error = models.TextField("邮件发送失败原因", blank=True, default="")
    recipients = models.CharField("收件人", max_length=500, blank=True, default="")
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "evaluation_run"
        verbose_name = "系统评测记录"
        verbose_name_plural = "系统评测记录"
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["status", "started_at"], name="idx_eval_status_started"),
        ]

    def __str__(self) -> str:
        return f"评测 #{self.pk} {self.status} 异常 {self.failed_checks}/{self.total_checks}"

    @property
    def passed_checks(self) -> int:
        return max(0, self.total_checks - self.failed_checks)

    @property
    def duration_ms(self) -> float | None:
        if self.started_at and self.finished_at:
            return round((self.finished_at - self.started_at).total_seconds() * 1000, 2)
        return None


class EvaluationResult(models.Model):
    run = models.ForeignKey(
        EvaluationRun,
        on_delete=models.CASCADE,
        related_name="results",
        verbose_name="所属评测",
    )
    check_key = models.CharField("检查标识", max_length=100)
    name = models.CharField("检查项", max_length=200)
    passed = models.BooleanField("是否通过", default=False)
    message = models.TextField("结果说明 / 错误原因", blank=True, default="")
    detail = models.JSONField("附加信息", default=dict, blank=True)
    duration_ms = models.FloatField("耗时（毫秒）", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "evaluation_result"
        verbose_name = "评测检查项"
        verbose_name_plural = "评测检查项"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["run", "check_key"], name="uq_evaluation_result_run_key"
            ),
        ]
        indexes = [
            models.Index(fields=["run", "passed"], name="idx_eval_result_run_passed"),
        ]

    def __str__(self) -> str:
        return f"{'PASS' if self.passed else 'FAIL'} {self.name}"
