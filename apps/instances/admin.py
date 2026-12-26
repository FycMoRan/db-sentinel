from django.contrib import admin

from apps.instances.models import DatabaseInstance


@admin.register(DatabaseInstance)
class DatabaseInstanceAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "host",
        "port",
        "db_type",
        "cluster",
        "environment",
        "is_active",
        "is_deleted",
    )
    list_filter = ("db_type", "environment", "status", "is_active", "is_deleted", "cluster")
    search_fields = ("name", "host", "description")
    list_select_related = ("cluster", "cluster__department")
    readonly_fields = ("created_at", "updated_at", "deleted_at")
