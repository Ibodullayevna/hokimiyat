from django.contrib import admin

from .models import (
    ExtensionRequest,
    InboxDocument,
    Signature,
    Task,
    TaskComment,
    TaskDelay,
    TaskDocument,
    TimelineEvent,
)


class DocumentInline(admin.TabularInline):
    model = TaskDocument
    extra = 0
    fields = ["name", "version", "uploaded_by_name", "uploaded_at", "channel", "scan_status"]
    readonly_fields = fields


class SignatureInline(admin.TabularInline):
    model = Signature
    extra = 0
    readonly_fields = ["signer_name", "stage", "round", "signed_at"]
    fields = readonly_fields


class TimelineInline(admin.TabularInline):
    model = TimelineEvent
    extra = 0
    readonly_fields = ["actor_name", "action", "from_status", "to_status", "reason", "occurred_at"]
    fields = readonly_fields


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = ["number", "title", "status", "direction", "executor", "due_at"]
    list_filter = ["status", "direction", "requirement", "is_mayor_task"]
    search_fields = ["number", "title"]
    readonly_fields = ["number", "sequence", "created_at", "updated_at"]
    inlines = [DocumentInline, SignatureInline, TimelineInline]


@admin.register(ExtensionRequest)
class ExtensionRequestAdmin(admin.ModelAdmin):
    list_display = ["task", "requested_by_name", "requested_due_at", "status", "created_at"]
    list_filter = ["status"]


@admin.register(InboxDocument)
class InboxDocumentAdmin(admin.ModelAdmin):
    list_display = ["name", "sender_name", "direction", "received_at", "attached_task"]
    list_filter = ["direction"]


admin.site.register(TaskComment)
admin.site.register(TaskDelay)
admin.site.site_header = "Hokimiyat boshqaruv paneli"
