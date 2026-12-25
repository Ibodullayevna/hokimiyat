from django.contrib import admin

from .models import Intake, IntakeFile, Portfolio, Protocol, ProtocolItem


class IntakeFileInline(admin.TabularInline):
    model = IntakeFile
    extra = 0
    raw_id_fields = ["document"]


@admin.register(Intake)
class IntakeAdmin(admin.ModelAdmin):
    list_display = ["key", "mahalla", "task", "status", "confidence", "estimated_qty", "created_at"]
    list_filter = ["status", "group"]
    raw_id_fields = ["sender", "hint_task", "task"]
    inlines = [IntakeFileInline]


class ProtocolItemInline(admin.TabularInline):
    model = ProtocolItem
    extra = 0
    raw_id_fields = ["task"]


@admin.register(Protocol)
class ProtocolAdmin(admin.ModelAdmin):
    list_display = ["number", "mahalla", "status", "recognized", "method", "created_at"]
    list_filter = ["status", "method"]
    raw_id_fields = ["intake", "uploaded_by", "hint_task"]
    inlines = [ProtocolItemInline]


@admin.register(Portfolio)
class PortfolioAdmin(admin.ModelAdmin):
    list_display = ["task", "status", "pages", "built_at", "note"]
    list_filter = ["status"]
    raw_id_fields = ["task"]
