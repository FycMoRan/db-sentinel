"""集群 CRUD API。"""

from __future__ import annotations

from django.db.models import Count, Q
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets
from rest_framework.permissions import IsAuthenticated

from apps.clusters.models import Cluster
from apps.clusters.serializers import ClusterSerializer
from common.audit import record_audit
from common.permissions import IsAdminOrDepartmentAdmin
from common.scoping import ensure_can_manage, scope_by_department


class ClusterViewSet(viewsets.ModelViewSet):
    serializer_class = ClusterSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["department", "db_type"]
    search_fields = ["name", "code", "description"]
    ordering_fields = ["id", "name", "code", "created_at"]
    ordering = ["id"]

    def get_queryset(self):
        queryset = (
            Cluster.objects.select_related("department")
            .annotate(instance_count=Count("instances", filter=Q(instances__is_deleted=False)))
            .order_by("id")
        )
        return scope_by_department(queryset, "department_id", self.request.user)

    def get_permissions(self):
        if self.action in {"create", "update", "partial_update", "destroy"}:
            return [IsAdminOrDepartmentAdmin()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        department = serializer.validated_data["department"]
        ensure_can_manage(self.request.user, department.pk)
        cluster = serializer.save()
        record_audit(
            user=self.request.user,
            action="create_cluster",
            object_type="cluster",
            object_id=cluster.pk,
            summary=f"创建集群 {cluster.name}",
            department=department,
            metadata={"code": cluster.code, "db_type": cluster.db_type},
            request=self.request,
        )

    def perform_update(self, serializer):
        old_department_id = serializer.instance.department_id
        ensure_can_manage(self.request.user, old_department_id)
        new_department = serializer.validated_data.get("department", serializer.instance.department)
        ensure_can_manage(self.request.user, new_department.pk)
        cluster = serializer.save()
        record_audit(
            user=self.request.user,
            action="update_cluster",
            object_type="cluster",
            object_id=cluster.pk,
            summary=f"更新集群 {cluster.name}",
            department=cluster.department,
            request=self.request,
        )

    def perform_destroy(self, instance):
        ensure_can_manage(self.request.user, instance.department_id)
        name, pk, department = instance.name, instance.pk, instance.department
        instance.delete()
        record_audit(
            user=self.request.user,
            action="delete_cluster",
            object_type="cluster",
            object_id=pk,
            summary=f"删除集群 {name}",
            department=department,
            request=self.request,
        )
