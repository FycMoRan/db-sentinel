"""每日实例统计序列化器。"""

from __future__ import annotations

from rest_framework import serializers

from apps.statistics.models import DailyInstanceStatistic


class DailyInstanceStatisticSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source="department.name", read_only=True)
    department_code = serializers.CharField(source="department.code", read_only=True)
    cluster_name = serializers.CharField(source="cluster.name", read_only=True)
    cluster_code = serializers.CharField(source="cluster.code", read_only=True)
    db_type = serializers.CharField(source="cluster.db_type", read_only=True)
    db_type_display = serializers.CharField(source="cluster.get_db_type_display", read_only=True)

    class Meta:
        model = DailyInstanceStatistic
        fields = [
            "id",
            "statistic_date",
            "department",
            "department_name",
            "department_code",
            "cluster",
            "cluster_name",
            "cluster_code",
            "db_type",
            "db_type_display",
            "instance_count",
            "active_instance_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class StatisticsCalculateSerializer(serializers.Serializer):
    date = serializers.DateField(required=False, help_text="统计日期，默认今天（Asia/Shanghai）。")
