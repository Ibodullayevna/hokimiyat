from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.audit.models import AuditCategory
from apps.audit.services import log_action
from apps.core.exceptions import WorkflowForbidden
from apps.core.permissions import Perm, has_permission, require
from apps.tasks import stats
from apps.tasks.review import reopen_waiting
from apps.tasks.services import principals_for

from . import reports
from .models import AIJob, AIReport, AISettings
from .serializers import AIReportSerializer, AISettingsSerializer, ReportCreateSerializer


class AISettingsView(APIView):
    """AI sozlamalari. API kalitlari faqat serverdagi .env faylida turadi."""

    permission_classes = [require(Perm.MANAGE_AI)]

    @extend_schema(tags=["ai"], responses=AISettingsSerializer, summary="AI sozlamalari")
    def get(self, request):
        return Response(AISettingsSerializer(AISettings.load()).data)

    @extend_schema(
        tags=["ai"], request=AISettingsSerializer, responses=AISettingsSerializer, summary="AI sozlamalarini saqlash"
    )
    def patch(self, request):
        config = AISettings.load()
        serializer = AISettingsSerializer(config, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        before = {key: getattr(config, key) for key in serializer.validated_data}
        serializer.save()
        changes = [
            f"{key}: {before[key]} → {value}"
            for key, value in serializer.validated_data.items()
            if before[key] != value
        ]
        if changes:
            log_action(
                request.user, "AI sozlamalari o'zgartirildi", AuditCategory.SETTINGS, description="; ".join(changes)
            )
            reopen_waiting()
        return Response(AISettingsSerializer(config).data)


class AIUsageView(APIView):
    """Joriy oydagi AI xarajati va navbat holati."""

    permission_classes = [require(Perm.MANAGE_AI)]

    @extend_schema(tags=["ai"], responses={200: dict}, summary="AI xarajati va navbat")
    def get(self, request):
        waiting = AIJob.objects.filter(status__in=[AIJob.Status.QUEUED, AIJob.Status.WAITING, AIJob.Status.RUNNING])
        oldest = waiting.order_by("created_at").first()
        return Response(
            {
                **stats.ai_usage(),
                "budget_usd": AISettings.load().monthly_budget_usd,
                "queue": waiting.count(),
                "queue_note": waiting.exclude(note="").values_list("note", flat=True).first() or "",
                "oldest_waiting": oldest.created_at if oldest else None,
            }
        )


@extend_schema_view(
    list=extend_schema(tags=["reports"], summary="Tahliliy hisobotlar"),
    retrieve=extend_schema(tags=["reports"], summary="Tahliliy hisobot"),
)
class AIReportViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = AIReportSerializer
    permission_classes = [require(Perm.VIEW_ANALYTICS)]
    filterset_fields = ["kind", "direction"]
    ordering_fields = ["created_at", "end"]
    throttle_scope = "reports"

    def get_throttles(self):
        # Every new report may cost money.
        return [ScopedRateThrottle()] if self.action == "create" else super().get_throttles()

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AIReport.objects.none()
        query = Q(pk__in=[])
        for principal in self._readers():
            if has_permission(principal, Perm.VIEW_ALL_TASKS):
                return AIReport.objects.select_related("direction")
            query |= Q(direction_id=principal.direction_id, direction__isnull=False)
        return AIReport.objects.filter(query).select_related("direction")

    def _readers(self):
        return [
            p
            for p in principals_for(self.request.user)
            if has_permission(p, Perm.VIEW_ANALYTICS)
            and (has_permission(p, Perm.VIEW_ALL_TASKS) or has_permission(p, Perm.VIEW_DIRECTION_TASKS))
        ]

    @extend_schema(
        tags=["reports"],
        request=ReportCreateSerializer,
        responses={201: AIReportSerializer},
        summary="Hisobot tayyorlash",
    )
    def create(self, request):
        serializer = ReportCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        direction = data.get("direction")
        readers = self._readers()
        if not any(has_permission(p, Perm.VIEW_ALL_TASKS) for p in readers):
            own = {p.direction_id: p.direction for p in readers if p.direction_id}
            if direction is None:
                direction = next(iter(own.values()), None)
            if direction is None or direction.pk not in own:
                raise WorkflowForbidden("Faqat o'z yo'nalishingiz bo'yicha hisobot olasiz.")
        if data["kind"] == AIReport.Kind.CUSTOM:
            start, end = data["start"], data["end"]
        else:
            start, end = reports.last_period(data["kind"], timezone.localdate())
        report = reports.build(kind=data["kind"], start=start, end=end, direction=direction, created_by=request.user)
        return Response(AIReportSerializer(report).data, status=status.HTTP_201_CREATED)
