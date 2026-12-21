from django.contrib import admin

from .models import Notification, TaskGroupMessage, TelegramGroupMember


@admin.register(TelegramGroupMember)
class TelegramGroupMemberAdmin(admin.ModelAdmin):
    list_display = ["full_name", "username", "telegram_id", "group", "is_active", "last_seen_at"]
    list_filter = ["is_active", "group"]
    search_fields = ["full_name", "username", "telegram_id"]


@admin.register(TaskGroupMessage)
class TaskGroupMessageAdmin(admin.ModelAdmin):
    list_display = ["task", "chat_id", "message_id", "created_at"]
    search_fields = ["task__number", "chat_id"]


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ["recipient", "kind", "title", "task", "created_at", "read_at", "telegram_sent"]
    list_filter = ["kind", "telegram_sent"]
    search_fields = ["recipient__full_name", "title"]
