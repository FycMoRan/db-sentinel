"""实例筛选器：支持 department / cluster / db_type / environment / status / is_active。"""

from __future__ import annotations

import django_filters

from apps.instances.models import DatabaseInstance


class DatabaseInstanceFilter(django_filters.FilterSet):
    department = django_filters.NumberFilter(field_name="cluster__department_id")

    class Meta:
        model = DatabaseInstance
        fields = ["cluster", "db_type", "environment", "status", "is_active", "rotation_enabled"]
