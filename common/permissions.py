"""角色级 DRF 权限类。数据行级（部门范围）校验在对应 ViewSet 内完成。"""

from rest_framework.permissions import BasePermission


class IsPlatformAdmin(BasePermission):
    message = "仅超级管理员可执行该操作。"

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(user and user.is_authenticated and user.is_platform_admin)


class IsAdminOrDepartmentAdmin(BasePermission):
    message = "仅超级管理员或部门管理员可执行该操作。"

    def has_permission(self, request, view) -> bool:
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (user.is_platform_admin or user.is_department_admin)
        )
