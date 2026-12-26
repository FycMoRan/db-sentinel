from django.contrib import admin

from apps.observability.models import AuditLog, RequestLog


@admin.register(RequestLog)
class RequestLogAdmin(admin.ModelAdmin):
    list_display = ("id", "method", "path", "status_code", "duration_ms", "created_at")
    list_filter = ("method", "status_code")
    search_fields = ("path", "request_id")
    readonly_fields = [field.name for field in RequestLog._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "actor_username",
        "action",
        "object_type",
        "object_id",
        "department",
        "created_at",
    )
    list_filter = ("action", "object_type", "department")
    search_fields = ("actor_username", "summary")
    list_select_related = ("actor", "department")
    readonly_fields = [field.name for field in AuditLog._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
