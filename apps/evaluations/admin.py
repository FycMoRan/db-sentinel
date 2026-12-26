from django.contrib import admin

from apps.evaluations.models import EvaluationResult, EvaluationRun


class EvaluationResultInline(admin.TabularInline):
    model = EvaluationResult
    extra = 0
    can_delete = False
    readonly_fields = (
        "check_key",
        "name",
        "passed",
        "message",
        "duration_ms",
        "created_at",
    )

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(EvaluationRun)
class EvaluationRunAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "started_at",
        "status",
        "total_checks",
        "failed_checks",
        "email_status",
        "trigger_type",
    )
    list_filter = ("status", "trigger_type", "email_status")
    search_fields = ("email_error", "recipients")
    list_select_related = ("triggered_by",)
    readonly_fields = [field.name for field in EvaluationRun._meta.fields]
    inlines = [EvaluationResultInline]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(EvaluationResult)
class EvaluationResultAdmin(admin.ModelAdmin):
    list_display = ("id", "run", "name", "passed", "duration_ms", "created_at")
    list_filter = ("passed",)
    search_fields = ("name", "message", "check_key")
    list_select_related = ("run",)
    readonly_fields = [field.name for field in EvaluationResult._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
