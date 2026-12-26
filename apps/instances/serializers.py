"""数据库实例序列化器。"""

from __future__ import annotations

from rest_framework import serializers

from apps.clusters.models import Cluster
from apps.instances.models import DatabaseInstance


class DatabaseInstanceSerializer(serializers.ModelSerializer):
    cluster_name = serializers.CharField(source="cluster.name", read_only=True)
    department_id = serializers.IntegerField(source="cluster.department_id", read_only=True)
    department_name = serializers.CharField(source="cluster.department.name", read_only=True)
    db_type_display = serializers.CharField(source="get_db_type_display", read_only=True)
    environment_display = serializers.CharField(source="get_environment_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    has_credential = serializers.SerializerMethodField()
    cluster = serializers.PrimaryKeyRelatedField(queryset=Cluster.objects.all())

    class Meta:
        model = DatabaseInstance
        fields = [
            "id",
            "name",
            "host",
            "port",
            "db_type",
            "db_type_display",
            "cluster",
            "cluster_name",
            "department_id",
            "department_name",
            "environment",
            "environment_display",
            "status",
            "status_display",
            "description",
            "is_active",
            "rotation_enabled",
            "has_credential",
            "is_deleted",
            "deleted_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "db_type_display",
            "cluster_name",
            "department_id",
            "department_name",
            "environment_display",
            "status_display",
            "has_credential",
            "is_deleted",
            "deleted_at",
            "created_at",
            "updated_at",
        ]
        # 模型带条件的唯一约束（is_deleted=False）由 validate() 手工校验，
        # 否则 DRF 自动生成的 UniqueTogetherValidator 会要求只读字段 is_deleted 参与输入。
        validators = []

    def get_has_credential(self, obj) -> bool:
        return bool(getattr(obj, "credential", None)) if hasattr(obj, "credential") else False

    def validate(self, attrs):
        instance = self.instance
        cluster = attrs.get("cluster", getattr(instance, "cluster", None))
        if cluster is None:
            raise serializers.ValidationError({"cluster": "必须选择所属集群。"})

        # 未显式传 db_type 时，默认与集群类型保持一致
        if instance is None and "db_type" not in attrs:
            attrs["db_type"] = cluster.db_type
        db_type = attrs.get("db_type", getattr(instance, "db_type", cluster.db_type))
        if db_type != cluster.db_type:
            raise serializers.ValidationError(
                {"db_type": f"实例类型必须与所属集群类型（{cluster.get_db_type_display()}）一致。"}
            )

        host = attrs.get("host", getattr(instance, "host", None))
        port = attrs.get("port", getattr(instance, "port", None))
        conflict = DatabaseInstance.objects.filter(
            is_deleted=False, host=host, port=port
        ).select_related("cluster")
        if instance is not None:
            conflict = conflict.exclude(pk=instance.pk)
        conflict = conflict.first()
        if conflict:
            raise serializers.ValidationError(
                {"host": f"该主机和端口已被实例 {conflict.name} 占用（同 host+port 不允许重复登记）。"}
            )

        name = attrs.get("name", getattr(instance, "name", None))
        same_name = DatabaseInstance.objects.filter(
            is_deleted=False, cluster=cluster, name=name
        )
        if instance is not None:
            same_name = same_name.exclude(pk=instance.pk)
        if same_name.exists():
            raise serializers.ValidationError({"name": "该集群下已存在同名实例。"})
        return attrs
