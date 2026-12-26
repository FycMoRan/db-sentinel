"""集群序列化器。"""

from __future__ import annotations

from rest_framework import serializers

from apps.clusters.models import Cluster


class ClusterSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    db_type_display = serializers.CharField(source="get_db_type_display", read_only=True)
    instance_count = serializers.SerializerMethodField()

    class Meta:
        model = Cluster
        fields = [
            "id",
            "name",
            "code",
            "department",
            "department_name",
            "db_type",
            "db_type_display",
            "description",
            "instance_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "department_name",
            "db_type_display",
            "instance_count",
            "created_at",
            "updated_at",
        ]

    def get_instance_count(self, obj) -> int:
        value = getattr(obj, "instance_count", None)
        return value if value is not None else obj.instances.filter(is_deleted=False).count()

    def validate(self, attrs):
        instance = self.instance
        department = attrs.get("department", getattr(instance, "department", None))
        name = attrs.get("name", getattr(instance, "name", None))
        db_type = attrs.get("db_type", getattr(instance, "db_type", None))

        if instance is not None:
            if db_type != instance.db_type and instance.instances.filter(is_deleted=False).exists():
                raise serializers.ValidationError(
                    {"db_type": "集群下仍有实例，不能修改数据库类型。"}
                )

        duplicate = Cluster.objects.filter(department=department, name=name)
        if instance is not None:
            duplicate = duplicate.exclude(pk=instance.pk)
        if duplicate.exists():
            raise serializers.ValidationError({"name": "该部门下已存在同名集群。"})
        return attrs
