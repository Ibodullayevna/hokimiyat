from django.contrib import admin

from .models import AIAnalysis, AICall, AIJob, AIReport


@admin.register(AIAnalysis)
class AIAnalysisAdmin(admin.ModelAdmin):
    list_display = ["submission", "model", "status", "decision", "confidence", "cost_usd", "created_at"]
    list_filter = ["status", "decision", "provider"]


@admin.register(AIJob)
class AIJobAdmin(admin.ModelAdmin):
    list_display = ["submission", "status", "attempts", "run_after", "note"]
    list_filter = ["status"]


@admin.register(AIReport)
class AIReportAdmin(admin.ModelAdmin):
    list_display = ["kind", "direction", "start", "end", "source", "created_at"]
    list_filter = ["kind", "source"]


@admin.register(AICall)
class AICallAdmin(admin.ModelAdmin):
    list_display = ["purpose", "model", "ok", "cost_usd", "latency_ms", "created_at"]
    list_filter = ["purpose", "ok"]
