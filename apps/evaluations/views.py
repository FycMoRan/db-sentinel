"""系统评测 API：查询历史、手动执行评测。"""

from __future__ import annotations

import logging

from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.utils import extend_schema
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.evaluations.models import EvaluationRun, EvaluationTrigger
from apps.evaluations.serializers import EvaluationRunSerializer
from apps.evaluations.services import EvaluationLocked, run_evaluation
from common.audit import record_audit
from common.permissions import IsPlatformAdmin

logger = logging.getLogger("db_sentinel")


class EvaluationRunViewSet(viewsets.ReadOnlyModelViewSet):
    """系统评测只能由超级管理员查看和触发。"""

    serializer_class = EvaluationRunSerializer
    permission_classes = [IsPlatformAdmin]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["status", "trigger_type", "email_status"]
    ordering_fields = ["id", "started_at", "failed_checks"]
    ordering = ["-id"]
    queryset = EvaluationRun.objects.select_related("triggered_by").prefetch_related("results")

    @extend_schema(request=None, responses=EvaluationRunSerializer)
    @action(detail=False, methods=["post"], url_path="run")
    def run(self, request):
        """同步执行一轮评测；耗时通常为几秒，包含邮件发送时间。"""
        try:
            run = run_evaluation(
                trigger_type=EvaluationTrigger.MANUAL,
                triggered_by=request.user,
            )
        except EvaluationLocked as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_409_CONFLICT)
        except Exception as exc:  # noqa: BLE001
            logger.exception("manual evaluation failed")
            return Response(
                {"detail": f"评测执行失败，请查看服务日志。{exc.__class__.__name__}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        record_audit(
            user=request.user,
            action="run_evaluation",
            object_type="evaluationrun",
            object_id=run.pk,
            summary=f"手动执行系统评测：{run.failed_checks} 项异常",
            metadata={
                "run_id": run.pk,
                "failed_checks": run.failed_checks,
                "total_checks": run.total_checks,
                "email_status": run.email_status,
            },
            request=request,
        )
        return Response(EvaluationRunSerializer(run).data, status=status.HTTP_200_OK)
