from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from apps.accounts.models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ("username", "email", "role", "department", "is_active", "is_staff")
    list_filter = ("role", "department", "is_active", "is_staff")
    fieldsets = DjangoUserAdmin.fieldsets + (
        ("平台角色", {"fields": ("role", "department")}),
    )
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        ("平台角色", {"fields": ("role", "department")}),
    )
