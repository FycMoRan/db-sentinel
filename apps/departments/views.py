"""部门 CRUD API。

权限矩阵：
- 超级管理员：查看全部、创建、修改、删除；
- 部门管理员：只能查看/修改自己所属部门，不能新建或删除部门；
- 运维人员：只能查看自己所属部门。
"""

from __future__ import annotations

from django.db.models import Count, Q
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets
from rest_framework.permissions import IsAuthenticated

from apps.departments.models import Department
from apps.departments.serializers import DepartmentSerializer
from common.audit import record_audit
from common.permissions import IsAdminOrDepartmentAdmin, IsPlatformAdmin
from common.scoping import ensure_can_manage, scope_by_department


class DepartmentViewSet(viewsets.ModelViewSet):
    serializer_class = DepartmentSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["code"]
    search_fields = ["name", "code", "description"]
    ordering_fields = ["id", "name", "code", "created_at"]
    ordering = ["id"]

    def get_queryset(self):
        queryset = Department.objects.annotate(
            cluster_count=Count("clusters", distinct=True),
            instance_count=Count(
                "clusters__instances",
                filter=Q(clusters__instances__is_deleted=False),
                distinct=True,
            ),
        )
        return scope_by_department(queryset, "id", self.request.user)

    def get_permissions(self):
        if self.action in {"create", "destroy"}:
            return [IsPlatformAdmin()]
        if self.action in {"update", "partial_update"}:
            return [IsAdminOrDepartmentAdmin()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        department = serializer.save()
        record_audit(
            user=self.request.user,
            action="create_department",
            object_type="department",
            object_id=department.pk,
            summary=f"创建部门 {department.name}",
            department=department,
            metadata={"code": department.code},
            request=self.request,
        )

    def perform_update(self, serializer):
        department = serializer.instance
        ensure_can_manage(self.request.user, department.pk)
        department = serializer.save()
        record_audit(
            user=self.request.user,
            action="update_department",
            object_type="department",
            object_id=department.pk,
            summary=f"更新部门 {department.name}",
            department=department,
            request=self.request,
        )

    def perform_destroy(self, instance):
        name, pk = instance.name, instance.pk
        instance.delete()
        record_audit(
            user=self.request.user,
            action="delete_department",
            object_type="department",
            object_id=pk,
            summary=f"删除部门 {name}",
            request=self.request,
        )
