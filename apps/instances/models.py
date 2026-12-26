"""数据库实例模型：平台核心资产。

设计要点：
1. 实例只关联到 Cluster，不冗余部门字段；通过 instance -> cluster -> department 获取部门，
   部门调整时不需要批量维护实例数据。
2. 删除使用软删除，保留历史探测、轮换和统计数据的外键关联。
3. 部门/集群级联关系采用 PROTECT，避免误删仍有下游资产的实体。
"""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.clusters.models import DatabaseType
from common.validators import validate_host


class Environment(models.TextChoices):
    DEV = "dev", "开发环境"
    TEST = "test", "测试环境"
    STAGING = "staging", "预发布环境"
    PROD = "prod", "生产环境"


class InstanceStatus(models.TextChoices):
    ACTIVE = "active", "运行中"
    MAINTENANCE = "maintenance", "维护中"
    OFFLINE = "offline", "已下线"


class DatabaseInstance(models.Model):
    name = models.CharField("实例名称", max_length=100)
    host = models.CharField(
        "主机地址",
        max_length=253,
        validators=[validate_host],
        help_text="支持 IPv4、IPv6 或可解析的主机名，例如 10.0.0.12 或 mysql-target。",
    )
    port = models.PositiveIntegerField(
        "TCP 端口", validators=[MinValueValidator(1), MaxValueValidator(65535)]
    )
    db_type = models.CharField(
        "数据库类型", max_length=20, choices=DatabaseType.choices, default=DatabaseType.MYSQL
    )
    cluster = models.ForeignKey(
        "clusters.Cluster",
        on_delete=models.PROTECT,
        related_name="instances",
        verbose_name="所属集群",
    )
    environment = models.CharField(
        "环境", max_length=20, choices=Environment.choices, default=Environment.DEV
    )
    status = models.CharField(
        "实例状态", max_length=20, choices=InstanceStatus.choices, default=InstanceStatus.ACTIVE
    )
    description = models.TextField("描述", blank=True, default="")
    is_active = models.BooleanField("是否启用", default=True)
    rotation_enabled = models.BooleanField("是否启用自动密码轮换", default=True)
    is_deleted = models.BooleanField("是否已软删除", default=False)
    deleted_at = models.DateTimeField("软删除时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "database_instance"
        verbose_name = "数据库实例"
        verbose_name_plural = "数据库实例"
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["cluster", "name"],
                condition=models.Q(is_deleted=False),
                name="uq_instance_cluster_name_active",
            ),
            models.UniqueConstraint(
                fields=["host", "port"],
                condition=models.Q(is_deleted=False),
                name="uq_instance_host_port_active",
            ),
        ]
        indexes = [
            models.Index(fields=["cluster", "is_deleted"], name="idx_instance_cluster_deleted"),
            models.Index(fields=["is_deleted", "environment"], name="idx_instance_deleted_env"),
            models.Index(fields=["is_deleted", "is_active"], name="idx_instance_deleted_active"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.host}:{self.port})"

    @property
    def department_id(self) -> int:
        return self.cluster.department_id

    def soft_delete(self) -> None:
        self.is_deleted = True
        self.is_active = False
        self.deleted_at = timezone.now()
        self.save(update_fields=["is_deleted", "is_active", "deleted_at", "updated_at"])

    def restore(self) -> None:
        self.is_deleted = False
        self.deleted_at = None
        self.is_active = True
        self.save(update_fields=["is_deleted", "is_active", "deleted_at", "updated_at"])
