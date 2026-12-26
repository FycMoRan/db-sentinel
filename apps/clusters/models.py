"""集群模型：隶属于部门，包含多个数据库实例。"""

from django.core.validators import RegexValidator
from django.db import models

CODE_VALIDATOR = RegexValidator(
    regex=r"^[a-z][a-z0-9_-]{1,31}$",
    message="编码需以小写字母开头，仅包含小写字母、数字、下划线和连字符，长度 2-32 位。",
)


class DatabaseType(models.TextChoices):
    MYSQL = "mysql", "MySQL"
    POSTGRESQL = "postgresql", "PostgreSQL"


class Cluster(models.Model):
    name = models.CharField("集群名称", max_length=100)
    code = models.CharField("集群编码", max_length=32, unique=True, validators=[CODE_VALIDATOR])
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.PROTECT,
        related_name="clusters",
        verbose_name="所属部门",
    )
    db_type = models.CharField("数据库类型", max_length=20, choices=DatabaseType.choices)
    description = models.TextField("集群描述", blank=True, default="")
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "cluster"
        verbose_name = "集群"
        verbose_name_plural = "集群"
        ordering = ["id"]
        constraints = [
            models.UniqueConstraint(
                fields=["department", "name"], name="uq_cluster_department_name"
            ),
        ]
        indexes = [
            models.Index(fields=["department", "db_type"], name="idx_cluster_dept_type"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.db_type})"
