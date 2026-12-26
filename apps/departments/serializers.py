"""部门序列化器。"""

from __future__ import annotations

from rest_framework import serializers

from apps.departments.models import Department


class DepartmentSerializer(serializers.ModelSerializer):
    cluster_count = serializers.SerializerMethodField()
    instance_count = serializers.SerializerMethodField()

    class Meta:
        model = Department
        fields = [
            "id",
            "name",
            "code",
            "description",
            "cluster_count",
            "instance_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "cluster_count", "instance_count", "created_at", "updated_at"]

    def get_cluster_count(self, obj) -> int:
        value = getattr(obj, "cluster_count", None)
        return value if value is not None else obj.clusters.count()

    def get_instance_count(self, obj) -> int:
        value = getattr(obj, "instance_count", None)
        if value is not None:
            return value
        return obj.clusters.filter(instances__is_deleted=False).distinct().count()
