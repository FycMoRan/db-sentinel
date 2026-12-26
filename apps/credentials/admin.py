from django.contrib import admin

from apps.credentials.models import CredentialRotationLog, InstanceCredential


@admin.register(InstanceCredential)
class InstanceCredentialAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "instance",
        "username",
        "version",
        "status",
        "rotated_at",
        "next_rotation_at",
    )
    list_filter = ("status",)
    search_fields = ("username", "instance__name", "instance__host")
    list_select_related = ("instance",)
    # 密文不在后台表单中编辑；密码只能通过轮换或人工核对流程变更
    readonly_fields = (
        "encrypted_password",
        "version",
        "rotated_at",
        "next_rotation_at",
        "status",
        "last_error",
        "created_at",
        "updated_at",
    )


@admin.register(CredentialRotationLog)
class CredentialRotationLogAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "instance",
        "old_version",
        "new_version",
        "status",
        "trigger_type",
        "started_at",
        "finished_at",
    )
    list_filter = ("status", "trigger_type")
    search_fields = ("instance__name",)
    list_select_related = ("instance", "triggered_by")
    readonly_fields = [field.name for field in CredentialRotationLog._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
