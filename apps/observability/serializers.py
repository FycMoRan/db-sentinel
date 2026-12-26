"""请求日志与审计日志序列化器。"""

from __future__ import annotations

from rest_framework import serializers

from apps.observability.models import AuditLog, RequestLog


class RequestLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = RequestLog
        fields = [
            "id",
            "method",
            "path",
            "status_code",
            "duration_ms",
            "request_id",
            "client_ip",
            "created_at",
        ]
        read_only_fields = fields


class AuditLogSerializer(serializers.ModelSerializer):
    department_name = serializers.SerializerMethodField()

    class Meta:
        model = AuditLog
        fields = [
            "id",
            "actor",
            "actor_username",
            "department",
            "department_name",
            "action",
            "object_type",
            "object_id",
            "summary",
            "metadata",
            "ip_address",
            "created_at",
        ]
        read_only_fields = fields

    def get_department_name(self, obj) -> str:
        return obj.department.name if obj.department_id else ""
