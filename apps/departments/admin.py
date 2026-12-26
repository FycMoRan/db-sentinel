from django.contrib import admin

from apps.departments.models import Department


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "code", "created_at", "updated_at")
    search_fields = ("name", "code")
    ordering = ("id",)
