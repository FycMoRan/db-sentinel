from django.contrib import admin

from apps.connectivity.models import ConnectivityCheck


@admin.register(ConnectivityCheck)
class ConnectivityCheckAdmin(admin.ModelAdmin):
    list_display = ("id", "instance", "status", "latency_ms", "trigger_type", "started_at")
    list_filter = ("status", "trigger_type")
    search_fields = ("instance__name", "instance__host")
    list_select_related = ("instance",)
    readonly_fields = [field.name for field in ConnectivityCheck._meta.fields]

    def has_add_permission(self, request):
        return False
