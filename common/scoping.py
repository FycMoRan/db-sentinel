"""按部门过滤 QuerySet 的通用辅助函数。"""

from __future__ import annotations

from django.db.models import QuerySet
from rest_framework.exceptions import PermissionDenied


def scope_by_department(queryset: QuerySet, field: str, user) -> QuerySet:
    """超级管理员不过滤；其他角色只能看到所属部门的数据。

    field 是 QuerySet 中可用于部门过滤的路径，例如 ``cluster__department_id``。
    非管理员没有归属部门时使用 ``None`` 过滤，结果为空，避免越权看到未分配数据。
    未认证/匿名用户（例如 drf-spectacular 生成 Schema 时）返回空 QuerySet，
    避免调用 ``is_platform_admin`` 抛异常，同时保留模型信息。
    """
    if not getattr(user, "is_authenticated", False) or not hasattr(user, "is_platform_admin"):
        return queryset.none()
    if user.is_platform_admin:
        return queryset
    return queryset.filter(**{field: user.department_id})


def ensure_can_manage(user, department_id: int | None) -> None:
    """写操作前的部门级权限校验。"""
    if not user.can_manage_department(department_id):
        raise PermissionDenied("无权管理该部门的数据。")


def ensure_platform_admin(user) -> None:
    if not user.is_platform_admin:
        raise PermissionDenied("仅超级管理员可执行该操作。")
