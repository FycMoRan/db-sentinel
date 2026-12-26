"""凭证管理与密码轮换 API。"""

from __future__ import annotations

import logging

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.credentials.models import (
    CredentialRotationLog,
    CredentialStatus,
    InstanceCredential,
    RotationTrigger,
)
from apps.credentials.rotation import reconcile_credential, rotate_credential
from apps.credentials.serializers import (
    CredentialCreateSerializer,
    CredentialReconcileSerializer,
    CredentialRotationLogSerializer,
    InstanceCredentialSerializer,
)
from apps.credentials.tasks import rotate_credential_task
from common.audit import record_audit
from common.permissions import IsAdminOrDepartmentAdmin
from common.scoping import ensure_can_manage, scope_by_department
from common.utils import is_truthy

logger = logging.getLogger("db_sentinel")


class InstanceCredentialViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """凭证只支持登记、查询、删除与受控轮换；不提供修改密码的普通 PUT/PATCH。"""

    serializer_class = InstanceCredentialSerializer
    permission_classes = [IsAdminOrDepartmentAdmin]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["status", "instance"]
    search_fields = ["username", "instance__name", "instance__host"]
    ordering_fields = ["id", "version", "rotated_at", "next_rotation_at", "created_at"]
    ordering = ["-id"]

    def get_queryset(self):
        # 已软删除实例的凭证不再出现在管理列表；恢复实例后凭证会重新可见，
        # 历史轮换记录仍保留在只读的 rotation-logs 中。
        queryset = (
            InstanceCredential.objects.filter(instance__is_deleted=False)
            .select_related("instance", "instance__cluster", "instance__cluster__department")
            .order_by("-id")
        )
        return scope_by_department(
            queryset, "instance__cluster__department_id", self.request.user
        )

    def get_serializer_class(self):
        if self.action == "create":
            return CredentialCreateSerializer
        if self.action == "reconcile":
            return CredentialReconcileSerializer
        return InstanceCredentialSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = serializer.validated_data["instance"]
        ensure_can_manage(request.user, instance.cluster.department_id)
        credential = serializer.save()
        record_audit(
            user=request.user,
            action="create_credential",
            object_type="instancecredential",
            object_id=credential.pk,
            summary=f"登记实例 {instance.name} 的凭证",
            department=instance.cluster.department,
            metadata={"instance_id": instance.pk, "username": credential.username},
            request=request,
        )
        return Response(
            InstanceCredentialSerializer(credential, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    def perform_destroy(self, instance):
        ensure_can_manage(self.request.user, instance.instance.cluster.department_id)
        credential_id, instance_id = instance.pk, instance.instance_id
        username = instance.username
        instance.delete()
        record_audit(
            user=self.request.user,
            action="delete_credential",
            object_type="instancecredential",
            object_id=credential_id,
            summary=f"删除平台登记的凭证（目标库账号 {username} 不会被删除）",
            metadata={"instance_id": instance_id},
            request=self.request,
        )

    @action(detail=True, methods=["post"], url_path="rotate")
    def rotate(self, request, pk=None):
        """手动轮换。

        默认提交 Celery 异步任务并返回 202；传 ?sync=1 时同步执行并返回结果。
        同步模式也用于 Worker 未启动时的手动运维。
        """
        credential = self.get_object()
        instance = credential.instance

        if instance.is_deleted or not instance.is_active:
            return Response(
                {"detail": "实例已停用或已软删除，不能轮换。"},
                status=status.HTTP_409_CONFLICT,
            )
        if not instance.rotation_enabled:
            return Response(
                {"detail": "该实例未启用自动密码轮换。"}, status=status.HTTP_409_CONFLICT
            )
        if credential.status in {
            CredentialStatus.RECONCILIATION_REQUIRED,
            CredentialStatus.CHANGING,
            CredentialStatus.VERIFYING,
        }:
            return Response(
                {"detail": "凭证处于轮换中或待人工核对状态，请先完成人工核对。"},
                status=status.HTTP_409_CONFLICT,
            )
        if credential.status == CredentialStatus.DISABLED:
            return Response({"detail": "凭证已停用。"}, status=status.HTTP_409_CONFLICT)

        if is_truthy(request.query_params.get("sync")):
            result = rotate_credential(
                credential.pk, trigger_type=RotationTrigger.MANUAL, triggered_by=request.user
            )
            self._audit_rotation(request, credential, result, task_id="")
            result_status = result.get("status")
            if result_status in {"skipped", "blocked"}:
                http_status = status.HTTP_409_CONFLICT
            elif result_status == "lock_unavailable":
                http_status = status.HTTP_503_SERVICE_UNAVAILABLE
            elif result_status == "not_found":
                http_status = status.HTTP_404_NOT_FOUND
            else:
                http_status = status.HTTP_200_OK
            refreshed = (
                InstanceCredential.objects.select_related(
                    "instance", "instance__cluster", "instance__cluster__department"
                )
                .filter(pk=credential.pk)
                .first()
            )
            payload = {"result": result}
            if refreshed is not None:
                payload["credential"] = InstanceCredentialSerializer(
                    refreshed, context={"request": request}
                ).data
            return Response(payload, status=http_status)

        try:
            task = rotate_credential_task.delay(
                credential.pk,
                trigger_type=RotationTrigger.MANUAL,
                triggered_by_id=request.user.pk,
            )
        except Exception:  # noqa: BLE001
            logger.exception("failed to enqueue rotation for credential %s", credential.pk)
            return Response(
                {"detail": "任务队列不可用，请稍后重试或使用同步模式（?sync=1）。"},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        record_audit(
            user=request.user,
            action="submit_rotation",
            object_type="instancecredential",
            object_id=credential.pk,
            summary=f"提交实例 {instance.name} 的密码轮换任务",
            department=instance.cluster.department,
            metadata={"task_id": task.id or "", "instance_id": instance.pk},
            request=request,
        )
        return Response(
            {
                "status": "submitted",
                "task_id": task.id or "",
                "credential_id": credential.pk,
                "instance_id": instance.pk,
            },
            status=status.HTTP_202_ACCEPTED,
        )

    @action(detail=True, methods=["post"], url_path="reconcile")
    def reconcile(self, request, pk=None):
        """对失败/待核对凭证进行人工恢复：验证并采纳目标库当前真实密码。"""
        credential = self.get_object()
        serializer = CredentialReconcileSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ensure_can_manage(request.user, credential.instance.cluster.department_id)
        try:
            result = reconcile_credential(
                credential.pk,
                serializer.validated_data["password"],
                triggered_by=request.user,
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        except RuntimeError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)

        refreshed = (
            InstanceCredential.objects.select_related(
                "instance", "instance__cluster", "instance__cluster__department"
            )
            .filter(pk=credential.pk)
            .first()
        )
        record_audit(
            user=request.user,
            action="reconcile_credential",
            object_type="instancecredential",
            object_id=credential.pk,
            summary=f"人工核对恢复实例 {credential.instance.name} 的凭证",
            department=credential.instance.cluster.department,
            metadata={"new_version": result.get("version")},
            request=request,
        )
        return Response(
            {
                "result": result,
                "credential": InstanceCredentialSerializer(
                    refreshed, context={"request": request}
                ).data,
            },
            status=status.HTTP_200_OK,
        )

    def _audit_rotation(self, request, credential, result: dict, task_id: str) -> None:
        record_audit(
            user=request.user,
            action="rotate_credential",
            object_type="instancecredential",
            object_id=credential.pk,
            summary=f"手动轮换实例 {credential.instance.name} 的密码：{result.get('status')}",
            department=credential.instance.cluster.department,
            metadata={
                "task_id": task_id,
                "status": result.get("status"),
                "old_version": result.get("old_version"),
                "new_version": result.get("new_version"),
            },
            request=request,
        )


class CredentialRotationLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CredentialRotationLogSerializer
    permission_classes = [IsAdminOrDepartmentAdmin]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["instance", "status", "trigger_type"]
    search_fields = ["instance__name", "instance__host", "error_message"]
    ordering_fields = ["id", "started_at", "finished_at"]
    ordering = ["-id"]

    def get_queryset(self):
        queryset = CredentialRotationLog.objects.select_related(
            "instance",
            "instance__cluster",
            "instance__cluster__department",
            "triggered_by",
        ).order_by("-id")
        return scope_by_department(
            queryset, "instance__cluster__department_id", self.request.user
        )
