"""部门模型：组织归属的顶层实体。"""

from django.core.validators import RegexValidator
from django.db import models

CODE_VALIDATOR = RegexValidator(
    regex=r"^[a-z][a-z0-9_-]{1,31}$",
    message="编码需以小写字母开头，仅包含小写字母、数字、下划线和连字符，长度 2-32 位。",
)


class Department(models.Model):
    name = models.CharField("部门名称", max_length=100, unique=True)
    code = models.CharField("部门编码", max_length=32, unique=True, validators=[CODE_VALIDATOR])
    description = models.TextField("部门描述", blank=True, default="")
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "department"
        verbose_name = "部门"
        verbose_name_plural = "部门"
        ordering = ["id"]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"
