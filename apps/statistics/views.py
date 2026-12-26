"""每日资产统计查询与手动重算 API。"""

from __future__ import annotations

import django_filters
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.statistics.models import DailyInstanceStatistic
from apps.statistics.serializers import (
    DailyInstanceStatisticSerializer,
    StatisticsCalculateSerializer,
)
from apps.statistics.services import calculate_daily_statistics
from common.audit import record_audit
from common.permissions import IsPlatformAdmin
from common.scoping import scope_by_department


class StatisticFilter(django_filters.FilterSet):
    date = django_filters.DateFilter(field_name="statistic_date")
    department = django_filters.NumberFilter(field_name="department_id")
    cluster = django_filters.NumberFilter(field_name="cluster_id")

    class Meta:
        model = DailyInstanceStatistic
        fields = []


class DailyInstanceStatisticViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = DailyInstanceStatisticSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = StatisticFilter
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    ordering_fields = ["id", "statistic_date", "instance_count", "department_id"]
    ordering = ["-statistic_date", "department_id", "cluster_id"]

    def get_queryset(self):
        queryset = DailyInstanceStatistic.objects.select_related(
            "department", "cluster"
        ).order_by("-statistic_date", "department_id", "cluster_id")
        return scope_by_department(queryset, "department_id", self.request.user)

    def get_permissions(self):
        if self.action == "calculate":
            return [IsPlatformAdmin()]
        return [IsAuthenticated()]

    @action(detail=False, methods=["post"], url_path="calculate")
    def calculate(self, request):
        """手动触发某一天的重算，幂等覆盖当天已有快照；默认统计今天。"""
        serializer = StatisticsCalculateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        day = serializer.validated_data.get("date") or timezone.localdate()
        result = calculate_daily_statistics(day)
        record_audit(
            user=request.user,
            action="recalculate_statistics",
            object_type="dailyinstancestatistic",
            object_id=day.isoformat(),
            summary=f"重算 {day} 的每日实例统计",
            metadata={"date": day.isoformat(), "result": result.get("status")},
            request=request,
        )
        http_status = (
            status.HTTP_200_OK
            if result.get("status") == "success"
            else status.HTTP_409_CONFLICT
        )
        return Response(result, status=http_status)
