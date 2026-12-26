"""系统评测序列化器。"""

from __future__ import annotations

from rest_framework import serializers

from apps.evaluations.models import EvaluationResult, EvaluationRun


class EvaluationResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = EvaluationResult
        fields = [
            "id",
            "check_key",
            "name",
            "passed",
            "message",
            "detail",
            "duration_ms",
        ]
        read_only_fields = fields


class EvaluationRunSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    trigger_type_display = serializers.CharField(
        source="get_trigger_type_display", read_only=True
    )
    email_status_display = serializers.CharField(
        source="get_email_status_display", read_only=True
    )
    triggered_by_username = serializers.SerializerMethodField()
    passed_checks = serializers.IntegerField(read_only=True)
    duration_ms = serializers.FloatField(read_only=True, allow_null=True)
    results = EvaluationResultSerializer(many=True, read_only=True)

    class Meta:
        model = EvaluationRun
        fields = [
            "id",
            "started_at",
            "finished_at",
            "status",
            "status_display",
            "trigger_type",
            "trigger_type_display",
            "triggered_by_username",
            "total_checks",
            "passed_checks",
            "failed_checks",
            "email_status",
            "email_status_display",
            "email_error",
            "recipients",
            "duration_ms",
            "results",
        ]
        read_only_fields = fields

    def get_triggered_by_username(self, obj) -> str:
        return obj.triggered_by.username if obj.triggered_by_id else ""
