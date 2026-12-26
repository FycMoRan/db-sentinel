"""请求耗时查询、审计日志查询与首页概览 API。"""

from __future__ import annotations

from datetime import timedelta

import django_filters
from django.db.models import Avg, Count, Max, Sum
from django.utils import timezone
from django_filters.rest_framework import DjangoFilterBackend
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import filters, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.clusters.models import Cluster
from apps.connectivity.models import ConnectivityCheck
from apps.credentials.models import CredentialStatus, InstanceCredential
from apps.departments.models import Department
from apps.instances.models import DatabaseInstance, Environment
from apps.observability.models import AuditLog, RequestLog
from apps.observability.serializers import AuditLogSerializer, RequestLogSerializer
from apps.statistics.models import DailyInstanceStatistic
from common.permissions import IsAdminOrDepartmentAdmin
from common.scoping import scope_by_department


class RequestLogFilter(django_filters.FilterSet):
    method = django_filters.CharFilter(field_name="method", lookup_expr="iexact")
    status_code = django_filters.NumberFilter(field_name="status_code")
    start = django_filters.DateTimeFilter(field_name="created_at", lookup_expr="gte")
    end = django_filters.DateTimeFilter(field_name="created_at", lookup_expr="lte")
    min_duration = django_filters.NumberFilter(field_name="duration_ms", lookup_expr="gte")

    class Meta:
        model = RequestLog
        fields = []


class RequestLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = RequestLogSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = RequestLogFilter
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    ordering_fields = ["id", "created_at", "duration_ms", "status_code"]
    ordering = ["-id"]

    def get_queryset(self):
        return RequestLog.objects.all().order_by("-id")


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AuditLogSerializer
    permission_classes = [IsAdminOrDepartmentAdmin]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["action", "object_type", "department"]
    search_fields = ["actor_username", "summary", "object_type", "object_id"]
    ordering_fields = ["id", "created_at"]
    ordering = ["-id"]

    def get_queryset(self):
        queryset = AuditLog.objects.select_related("actor", "department").order_by("-id")
        return scope_by_department(queryset, "department_id", self.request.user)


class DashboardOverviewView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: OpenApiTypes.OBJECT})
    def get(self, request):
        user = request.user
        now = timezone.now()
        since = now - timedelta(hours=24)

        departments = Department.objects.all()
        clusters = Cluster.objects.all()
        instances = DatabaseInstance.objects.filter(is_deleted=False)
        credentials = InstanceCredential.objects.filter(instance__is_deleted=False)
        statistics = DailyInstanceStatistic.objects.all()
        probes = ConnectivityCheck.objects.all()

        if not user.is_platform_admin:
            departments = departments.filter(pk=user.department_id)
            clusters = scope_by_department(clusters, "department_id", user)
            instances = scope_by_department(instances, "cluster__department_id", user)
            credentials = scope_by_department(
                credentials, "instance__cluster__department_id", user
            )
            statistics = scope_by_department(statistics, "department_id", user)
            probes = scope_by_department(probes, "instance__cluster__department_id", user)

        env_labels = dict(Environment.choices)
        env_rows = (
            instances.values("environment")
            .annotate(count=Count("id"))
            .order_by("environment")
        )
        environment_breakdown = [
            {
                "environment": row["environment"],
                "label": env_labels.get(row["environment"], row["environment"]),
                "count": row["count"],
            }
            for row in env_rows
        ]

        credential_labels = dict(CredentialStatus.choices)
        credential_rows = (
            credentials.values("status").annotate(count=Count("id")).order_by("status")
        )
        credential_breakdown = [
            {
                "status": row["status"],
                "label": credential_labels.get(row["status"], row["status"]),
                "count": row["count"],
            }
            for row in credential_rows
        ]

        latest_stat_date = statistics.aggregate(day=Max("statistic_date"))["day"]
        latest_stats = {
            "date": latest_stat_date.isoformat() if latest_stat_date else None,
            "cluster_rows": 0,
            "instance_count": 0,
            "active_instance_count": 0,
        }
        if latest_stat_date:
            day_rows = statistics.filter(statistic_date=latest_stat_date)
            latest_stats.update(
                {
                    "cluster_rows": day_rows.count(),
                    "instance_count": day_rows.aggregate(total=Sum("instance_count"))[
                        "total"
                    ]
                    or 0,
                    "active_instance_count": day_rows.aggregate(
                        total=Sum("active_instance_count")
                    )["total"]
                    or 0,
                }
            )

        probe_rows = (
            probes.filter(started_at__gte=since)
            .values("status")
            .annotate(count=Count("id"))
        )
        probe_breakdown = {row["status"]: row["count"] for row in probe_rows}
        probe_success = probe_breakdown.get("success", 0)
        probe_failed = probe_breakdown.get("failed", 0)
        probe_finished = probe_success + probe_failed

        request_qs = RequestLog.objects.filter(created_at__gte=since)
        request_agg = request_qs.aggregate(
            total=Count("id"), average=Avg("duration_ms"), maximum=Max("duration_ms")
        )
        durations = list(
            request_qs.order_by("-id").values_list("duration_ms", flat=True)[:5000]
        )
        p95 = None
        if durations:
            ordered = sorted(durations)
            p95 = round(ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))], 2)

        return Response(
            {
                "generated_at": now.isoformat(),
                "scope": "all" if user.is_platform_admin else "department",
                "counts": {
                    "departments": departments.count(),
                    "clusters": clusters.count(),
                    "instances": instances.count(),
                    "active_instances": instances.filter(is_active=True).count(),
                    "credentials": credentials.count(),
                    "credentials_active": credentials.filter(
                        status=CredentialStatus.ACTIVE
                    ).count(),
                },
                "environment_breakdown": environment_breakdown,
                "credential_breakdown": credential_breakdown,
                "latest_statistics": latest_stats,
                "connectivity_24h": {
                    "success": probe_success,
                    "failed": probe_failed,
                    "pending": probe_breakdown.get("pending", 0),
                    "success_rate": round(probe_success / probe_finished * 100, 2)
                    if probe_finished
                    else None,
                },
                "requests_24h": {
                    "total": request_agg["total"] or 0,
                    "average_ms": round(request_agg["average"], 2)
                    if request_agg["average"] is not None
                    else 0,
                    "max_ms": round(request_agg["maximum"], 2)
                    if request_agg["maximum"] is not None
                    else 0,
                    "p95_ms": p95,
                },
            }
        )
