from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Delegation, RegistrationRequest, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ["username", "full_name", "role", "direction", "mahalla", "is_active"]
    list_filter = ["role", "direction", "is_active"]
    search_fields = ["username", "full_name", "phone", "telegram_id"]
    ordering = ["full_name"]
    fieldsets = BaseUserAdmin.fieldsets + (
        ("Hokimiyat", {"fields": ("full_name", "role", "position", "direction", "mahalla", "telegram_id", "phone")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("Hokimiyat", {"fields": ("full_name", "role", "position", "direction", "mahalla")}),
    )

    def save_model(self, request, obj, form, change):
        if "is_active" in form.changed_data:
            obj.set_access(active=obj.is_active, blocked=change and not obj.is_active)
        super().save_model(request, obj, form, change)


@admin.register(Delegation)
class DelegationAdmin(admin.ModelAdmin):
    list_display = ["owner", "substitute", "start", "end", "revoked_at"]


@admin.register(RegistrationRequest)
class RegistrationRequestAdmin(admin.ModelAdmin):
    list_display = ["full_name", "telegram_id", "phone", "status", "created_at"]
    list_filter = ["status"]
