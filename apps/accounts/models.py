"""自定义用户模型。

用户登录密码使用 Django 的 PBKDF2 哈希（不可逆）保存；
数据库实例凭证则使用 Fernet 对称加密（可逆），两者用途不同，不能混用。
"""

from django.contrib.auth.models import AbstractUser
from django.contrib.auth.models import UserManager as DjangoUserManager
from django.db import models


class UserRole(models.TextChoices):
    ADMIN = "admin", "超级管理员"
    DEPARTMENT_ADMIN = "department_admin", "部门管理员"
    OPERATOR = "operator", "运维人员"


class UserManager(DjangoUserManager):
    """保证命令行 createsuperuser 创建的用户拥有平台管理员角色。"""

    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("role", UserRole.ADMIN)
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    email = models.EmailField("邮箱", blank=True, default="")
    department = models.ForeignKey(
        "departments.Department",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="members",
        verbose_name="所属部门",
    )
    role = models.CharField("角色", max_length=20, choices=UserRole.choices, default=UserRole.OPERATOR)

    objects = UserManager()

    class Meta:
        db_table = "accounts_user"
        verbose_name = "平台用户"
        verbose_name_plural = "平台用户"
        ordering = ["id"]

    @property
    def is_platform_admin(self) -> bool:
        """平台最高权限：超级管理员角色或 Django superuser。"""
        return self.role == UserRole.ADMIN or self.is_superuser

    @property
    def is_department_admin(self) -> bool:
        return self.role == UserRole.DEPARTMENT_ADMIN

    def can_manage_department(self, department_id: int | None) -> bool:
        """超级管理员可管理任意部门；部门管理员只能管理所属部门。"""
        if self.is_platform_admin:
            return True
        return self.is_department_admin and department_id is not None and self.department_id == department_id

    def can_view_department(self, department_id: int | None) -> bool:
        if self.is_platform_admin:
            return True
        return department_id is not None and self.department_id == department_id

    def __str__(self) -> str:
        return self.username
