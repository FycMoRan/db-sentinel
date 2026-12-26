"""连通性探测历史查询 API（探测触发入口在实例 ViewSet 上）。"""

from __future__ import annotations

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets
from rest_framework.permissions import IsAuthenticated

from apps.connectivity.models import ConnectivityCheck
from apps.connectivity.serializers import ConnectivityCheckSerializer
from common.scoping import scope_by_department


class ConnectivityCheckViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = ConnectivityCheckSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["instance", "status", "trigger_type"]
    search_fields = ["instance__name", "instance__host", "error_message"]
    ordering_fields = ["id", "started_at", "finished_at", "latency_ms"]
    ordering = ["-id"]

    def get_queryset(self):
        queryset = ConnectivityCheck.objects.select_related(
            "instance", "instance__cluster", "instance__cluster__department"
        ).order_by("-id")
        return scope_by_department(
            queryset, "instance__cluster__department_id", self.request.user
        )
