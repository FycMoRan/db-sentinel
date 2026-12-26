"""连通性探测记录序列化器。"""

from __future__ import annotations

from rest_framework import serializers

from apps.connectivity.models import ConnectivityCheck


class ConnectivityCheckSerializer(serializers.ModelSerializer):
    instance_name = serializers.CharField(source="instance.name", read_only=True)
    host = serializers.CharField(source="instance.host", read_only=True)
    port = serializers.IntegerField(source="instance.port", read_only=True)
    cluster_name = serializers.CharField(source="instance.cluster.name", read_only=True)
    department_name = serializers.CharField(
        source="instance.cluster.department.name", read_only=True
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    trigger_type_display = serializers.CharField(source="get_trigger_type_display", read_only=True)

    class Meta:
        model = ConnectivityCheck
        fields = [
            "id",
            "instance",
            "instance_name",
            "host",
            "port",
            "cluster_name",
            "department_name",
            "status",
            "status_display",
            "latency_ms",
            "resolved_ip",
            "error_message",
            "trigger_type",
            "trigger_type_display",
            "task_id",
            "started_at",
            "finished_at",
        ]
        read_only_fields = fields
