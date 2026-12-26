"""实例凭证与轮换历史模型。

安全约束：
1. 密码只以 Fernet 密文形式存储，模型和 API 中都不存在明文密码字段；
2. 轮换日志不保存新旧密码，只保留版本、结果、时间、错误摘要；
3. 账号与密码的轮换记录可追溯，但不可从日志反推密码。
"""

from django.db import models

from common.validators import validate_account_host, validate_account_name


class CredentialStatus(models.TextChoices):
    PENDING = "pending", "待轮换"
    CHANGING = "changing", "正在修改目标库密码"
    VERIFYING = "verifying", "正在验证新密码"
    ACTIVE = "active", "正常"
    FAILED = "failed", "轮换失败"
    RECONCILIATION_REQUIRED = "reconciliation_required", "待人工核对"
    DISABLED = "disabled", "已停用"


class RotationStatus(models.TextChoices):
    SUCCESS = "success", "成功"
    FAILED = "failed", "失败"
    RECONCILIATION_REQUIRED = "reconciliation_required", "待人工核对"
    RECONCILED = "reconciled", "人工核对恢复"


class RotationTrigger(models.TextChoices):
    MANUAL = "manual", "手动触发"
    SCHEDULED = "scheduled", "定时触发"


class InstanceCredential(models.Model):
    """每个实例维护一套受管理账号凭证，因此与实例是一对一关系。"""

    instance = models.OneToOneField(
        "instances.DatabaseInstance",
        on_delete=models.CASCADE,
        related_name="credential",
        verbose_name="对应实例",
    )
    username = models.CharField(
        "数据库账号", max_length=128, validators=[validate_account_name]
    )
    account_host = models.CharField(
        "MySQL 账号主机",
        max_length=255,
        default="%",
        validators=[validate_account_host],
        help_text="仅 MySQL 使用，对应账号的 @'host' 部分；PostgreSQL 忽略。",
    )
    encrypted_password = models.TextField("Fernet 加密后的密码")
    version = models.PositiveIntegerField("密码版本", default=1)
    status = models.CharField(
        "凭证状态", max_length=32, choices=CredentialStatus.choices, default=CredentialStatus.ACTIVE
    )
    rotated_at = models.DateTimeField("最近轮换时间", null=True, blank=True)
    next_rotation_at = models.DateTimeField("下次计划轮换时间", null=True, blank=True)
    last_error = models.TextField("最近一次失败原因", blank=True, default="")
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "instance_credential"
        verbose_name = "实例凭证"
        verbose_name_plural = "实例凭证"
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["next_rotation_at"], name="idx_credential_next_rotation"),
            models.Index(fields=["status"], name="idx_credential_status"),
        ]

    def __str__(self) -> str:
        return f"{self.instance.name} / {self.username} (v{self.version})"


class CredentialRotationLog(models.Model):
    instance = models.ForeignKey(
        "instances.DatabaseInstance",
        on_delete=models.CASCADE,
        related_name="rotation_logs",
        verbose_name="对应实例",
    )
    triggered_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        verbose_name="触发人",
    )
    old_version = models.PositiveIntegerField("旧版本")
    new_version = models.PositiveIntegerField("新版本")
    status = models.CharField("执行结果", max_length=32, choices=RotationStatus.choices)
    trigger_type = models.CharField(
        "触发方式", max_length=16, choices=RotationTrigger.choices, default=RotationTrigger.MANUAL
    )
    task_id = models.CharField("Celery 任务 ID", max_length=128, blank=True, default="")
    started_at = models.DateTimeField("开始时间")
    finished_at = models.DateTimeField("结束时间", null=True, blank=True)
    error_message = models.TextField("失败原因（已脱敏）", blank=True, default="")

    class Meta:
        db_table = "credential_rotation_log"
        verbose_name = "密码轮换记录"
        verbose_name_plural = "密码轮换记录"
        ordering = ["-id"]
        indexes = [
            models.Index(fields=["instance", "started_at"], name="idx_rotation_instance_start"),
            models.Index(fields=["status"], name="idx_rotation_status"),
        ]

    def __str__(self) -> str:
        return f"{self.instance.name} v{self.old_version}->v{self.new_version} {self.status}"
