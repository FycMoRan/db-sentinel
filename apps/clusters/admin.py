from django.contrib import admin

from apps.clusters.models import Cluster


@admin.register(Cluster)
class ClusterAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "code", "department", "db_type", "created_at")
    list_filter = ("department", "db_type")
    search_fields = ("name", "code")
    list_select_related = ("department",)
