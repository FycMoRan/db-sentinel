"""数据库实例 CRUD、软删除恢复与 TCP 连通性探测入口。"""

from __future__ import annotations

from django.db.models import Q
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.connectivity.models import ConnectivityCheck, ProbeStatus, ProbeTrigger
from apps.connectivity.serializers import ConnectivityCheckSerializer
from apps.connectivity.services import run_connectivity_check
from apps.connectivity.tasks import run_connectivity_check_task
from apps.instances.filters import DatabaseInstanceFilter
from apps.instances.models import DatabaseInstance
from apps.instances.serializers import DatabaseInstanceSerializer
from common.audit import record_audit
from common.permissions import IsAdminOrDepartmentAdmin, IsPlatformAdmin
from common.scoping import ensure_can_manage, scope_by_department
from common.utils import is_truthy


class DatabaseInstanceViewSet(viewsets.ModelViewSet):
    serializer_class = DatabaseInstanceSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = DatabaseInstanceFilter
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "host", "description"]
    ordering_fields = ["id", "name", "host", "port", "created_at"]
    ordering = ["-id"]

    def get_queryset(self):
        queryset = DatabaseInstance.objects.select_related(
            "cluster", "cluster__department", "credential"
        ).order_by("-id")
        if self.action != "restore":
            queryset = queryset.filter(is_deleted=False)
        return scope_by_department(queryset, "cluster__department_id", self.request.user)

    def get_permissions(self):
        if self.action in {"create", "update", "partial_update", "destroy"}:
            return [IsAdminOrDepartmentAdmin()]
        if self.action == "restore":
            return [IsPlatformAdmin()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        cluster = serializer.validated_data["cluster"]
        ensure_can_manage(self.request.user, cluster.department_id)
        instance = serializer.save()
        record_audit(
            user=self.request.user,
            action="create_instance",
            object_type="databaseinstance",
            object_id=instance.pk,
            summary=f"创建实例 {instance.name}",
            department=cluster.department,
            metadata={"host": instance.host, "port": instance.port, "db_type": instance.db_type},
            request=self.request,
        )

    def perform_update(self, serializer):
        old_department_id = serializer.instance.cluster.department_id
        ensure_can_manage(self.request.user, old_department_id)
        new_cluster = serializer.validated_data.get("cluster", serializer.instance.cluster)
        ensure_can_manage(self.request.user, new_cluster.department_id)
        instance = serializer.save()
        record_audit(
            user=self.request.user,
            action="update_instance",
            object_type="databaseinstance",
            object_id=instance.pk,
            summary=f"更新实例 {instance.name}",
            department=instance.cluster.department,
            metadata={"host": instance.host, "port": instance.port},
            request=self.request,
        )

    def perform_destroy(self, instance):
        ensure_can_manage(self.request.user, instance.cluster.department_id)
        name, pk, department = instance.name, instance.pk, instance.cluster.department
        instance.soft_delete()
        record_audit(
            user=self.request.user,
            action="soft_delete_instance",
            object_type="databaseinstance",
            object_id=pk,
            summary=f"软删除实例 {name}",
            department=department,
            request=self.request,
        )

    @action(detail=True, methods=["post"], url_path="restore")
    def restore(self, request, pk=None):
        """恢复软删除实例（仅超级管理员）。

        恢复前必须重新检查 host+port、cluster+name 的活跃唯一约束，
        否则数据库唯一索引会抛出冲突。
        """
        instance = self.get_object()
        if not instance.is_deleted:
            return Response({"detail": "该实例未被删除，无需恢复。"}, status=status.HTTP_400_BAD_REQUEST)
        conflict = (
            DatabaseInstance.objects.filter(is_deleted=False)
            .exclude(pk=instance.pk)
            .filter(
                Q(cluster=instance.cluster, name=instance.name)
                | Q(host=instance.host, port=instance.port)
            )
            .first()
        )
        if conflict:
            raise ValidationError("恢复失败：已存在同 host+port 或同集群同名的活跃实例。")
        instance.restore()
        record_audit(
            user=request.user,
            action="restore_instance",
            object_type="databaseinstance",
            object_id=instance.pk,
            summary=f"恢复实例 {instance.name}",
            department=instance.cluster.department,
            request=request,
        )
        return Response(
            DatabaseInstanceSerializer(instance, context=self.get_serializer_context()).data,
            status=status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"], url_path="connectivity-check")
    def connectivity_check(self, request, pk=None):
        """探测实例 TCP 端口是否可达。

        默认同步执行并返回探测结果（UI 即用即得）；传 ``?async=1`` 时提交 Celery 异步任务。
        真正的线程/进程级异步由 Celery Worker 完成，HTTP 层仅持有短超时 Socket。
        """
        instance = self.get_object()
        async_mode = is_truthy(request.query_params.get("async"))
        check = ConnectivityCheck.objects.create(
            instance=instance,
            status=ProbeStatus.PENDING,
            trigger_type=ProbeTrigger.MANUAL,
            started_at=timezone.now(),
        )

        if async_mode:
            try:
                task = run_connectivity_check_task.delay(check.pk)
            except Exception:  # noqa: BLE001
                check.status = ProbeStatus.FAILED
                check.error_message = "任务队列不可用，未能提交探测。"
                check.finished_at = timezone.now()
                check.save(update_fields=["status", "error_message", "finished_at"])
                return Response(
                    {"detail": "任务队列不可用，请稍后重试或使用同步模式。"},
                    status=status.HTTP_503_SERVICE_UNAVAILABLE,
                )
            check.task_id = task.id or ""
            check.save(update_fields=["task_id"])
            # EAGER 测试模式或任务恰好很快完成时，让响应直接反映最终结果
            check.refresh_from_db()
            record_audit(
                user=request.user,
                action="trigger_connectivity_check",
                object_type="databaseinstance",
                object_id=instance.pk,
                summary=f"提交异步 TCP 探测 {instance.name}",
                department=instance.cluster.department,
                request=request,
            )
            return Response(
                ConnectivityCheckSerializer(check, context={"request": request}).data,
                status=status.HTTP_202_ACCEPTED,
            )

        run_connectivity_check(check.pk)
        check.refresh_from_db()
        record_audit(
            user=request.user,
            action="connectivity_check",
            object_type="databaseinstance",
            object_id=instance.pk,
            summary=f"TCP 探测 {instance.name}: {check.status}",
            department=instance.cluster.department,
            metadata={"check_id": check.pk, "status": check.status},
            request=request,
        )
        return Response(
            ConnectivityCheckSerializer(check, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )
