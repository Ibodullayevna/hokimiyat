from django.contrib import admin

from .models import Direction, Mahalla, TelegramGroup


@admin.register(Direction)
class DirectionAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "deputy"]
    search_fields = ["name", "code"]


@admin.register(Mahalla)
class MahallaAdmin(admin.ModelAdmin):
    list_display = ["name", "active", "manager"]
    list_filter = ["active"]
    search_fields = ["name"]


@admin.register(TelegramGroup)
class TelegramGroupAdmin(admin.ModelAdmin):
    list_display = ["name", "telegram_id", "direction", "mahalla", "status"]
    list_filter = ["status", "direction"]
    search_fields = ["name", "telegram_id"]
