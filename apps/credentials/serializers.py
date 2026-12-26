"""凭证、轮换与核对序列化器。任何序列化器都不输出密码明文或密文。"""

from __future__ import annotations

from rest_framework import serializers

from apps.credentials.adapters import rotation_admin_configured
from apps.credentials.models import (
    CredentialRotationLog,
    InstanceCredential,
)
from apps.instances.models import DatabaseInstance


class InstanceCredentialSerializer(serializers.ModelSerializer):
    instance_name = serializers.CharField(source="instance.name", read_only=True)
    host = serializers.CharField(source="instance.host", read_only=True)
    port = serializers.IntegerField(source="instance.port", read_only=True)
    db_type = serializers.CharField(source="instance.db_type", read_only=True)
    db_type_display = serializers.CharField(
        source="instance.get_db_type_display", read_only=True
    )
    department_id = serializers.IntegerField(
        source="instance.cluster.department_id", read_only=True
    )
    department_name = serializers.CharField(
        source="instance.cluster.department.name", read_only=True
    )
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    rotation_enabled = serializers.BooleanField(
        source="instance.rotation_enabled", read_only=True
    )
    rotation_admin_configured = serializers.SerializerMethodField()

    class Meta:
        model = InstanceCredential
        fields = [
            "id",
            "instance",
            "instance_name",
            "host",
            "port",
            "db_type",
            "db_type_display",
            "department_id",
            "department_name",
            "username",
            "account_host",
            "version",
            "status",
            "status_display",
            "rotation_enabled",
            "rotation_admin_configured",
            "rotated_at",
            "next_rotation_at",
            "last_error",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_rotation_admin_configured(self, obj) -> bool:
        return rotation_admin_configured(obj.instance.db_type)


class CredentialCreateSerializer(serializers.ModelSerializer):
    instance = serializers.PrimaryKeyRelatedField(
        queryset=DatabaseInstance.objects.filter(is_deleted=False)
    )
    password = serializers.CharField(
        max_length=256, min_length=8, trim_whitespace=False, write_only=True
    )
    account_host = serializers.CharField(max_length=255, required=False, default="%")

    class Meta:
        model = InstanceCredential
        fields = ["instance", "username", "password", "account_host"]

    def validate_instance(self, value):
        if InstanceCredential.objects.filter(instance=value).exists():
            raise serializers.ValidationError("该实例已登记凭证，请使用轮换或人工核对流程更新密码。")
        return value

    def validate_password(self, value):
        if not value.strip():
            raise serializers.ValidationError("密码不能为空白字符。")
        return value

    def create(self, validated_data):
        from apps.credentials.rotation import provision_credential

        password = validated_data.pop("password")
        try:
            return provision_credential(password=password, **validated_data)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc)) from exc


class CredentialReconcileSerializer(serializers.Serializer):
    password = serializers.CharField(
        max_length=256, min_length=1, trim_whitespace=False, write_only=True
    )


class CredentialRotationLogSerializer(serializers.ModelSerializer):
    instance_name = serializers.CharField(source="instance.name", read_only=True)
    host = serializers.CharField(source="instance.host", read_only=True)
    port = serializers.IntegerField(source="instance.port", read_only=True)
    department_id = serializers.IntegerField(
        source="instance.cluster.department_id", read_only=True
    )
    department_name = serializers.CharField(
        source="instance.cluster.department.name", read_only=True
    )
    triggered_by_username = serializers.SerializerMethodField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    trigger_type_display = serializers.CharField(
        source="get_trigger_type_display", read_only=True
    )
    duration_ms = serializers.SerializerMethodField()

    class Meta:
        model = CredentialRotationLog
        fields = [
            "id",
            "instance",
            "instance_name",
            "host",
            "port",
            "department_id",
            "department_name",
            "triggered_by_username",
            "old_version",
            "new_version",
            "status",
            "status_display",
            "trigger_type",
            "trigger_type_display",
            "task_id",
            "started_at",
            "finished_at",
            "duration_ms",
            "error_message",
        ]
        read_only_fields = fields

    def get_triggered_by_username(self, obj) -> str:
        return obj.triggered_by.username if obj.triggered_by_id else ""

    def get_duration_ms(self, obj) -> float | None:
        if obj.started_at and obj.finished_at:
            return round((obj.finished_at - obj.started_at).total_seconds() * 1000, 2)
        return None
