from django.contrib import admin

from apps.statistics.models import DailyInstanceStatistic


@admin.register(DailyInstanceStatistic)
class DailyInstanceStatisticAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "statistic_date",
        "department",
        "cluster",
        "instance_count",
        "active_instance_count",
    )
    list_filter = ("statistic_date", "department")
    search_fields = ("cluster__name", "department__name")
    list_select_related = ("department", "cluster")
    readonly_fields = ("created_at", "updated_at")
