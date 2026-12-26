import platform

import django
from django.conf import settings
from django.db import connection
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.audit.models import AuditCategory
from apps.audit.services import log_action
from apps.organization.models import Direction
from apps.tasks.models import Task, TaskDocument

from . import build
from .models import Deployment, PlatformSettings
from .permissions import Perm, require
from .serializers import PlatformSettingsSerializer, SystemInfoSerializer


class PlatformSettingsView(APIView):
    """Platforma sozlamalari: o'qish — hamma; o'zgartirish — administrator."""

    permission_classes = [require(Perm.MANAGE_SETTINGS, read_any=True)]

    @extend_schema(tags=["settings"], responses=PlatformSettingsSerializer, summary="Sozlamalarni olish")
    def get(self, request):
        return Response(PlatformSettingsSerializer(PlatformSettings.load()).data)

    @extend_schema(
        tags=["settings"],
        request=PlatformSettingsSerializer,
        responses=PlatformSettingsSerializer,
        summary="Sozlamalarni saqlash",
    )
    def put(self, request):
        return self._save(request, partial=False)

    @extend_schema(
        tags=["settings"],
        request=PlatformSettingsSerializer,
        responses=PlatformSettingsSerializer,
        summary="Sozlamalarni qisman yangilash",
    )
    def patch(self, request):
        return self._save(request, partial=True)

    def _save(self, request, partial):
        serializer = PlatformSettingsSerializer(PlatformSettings.load(), data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        log_action(request.user, "Platforma sozlamalari o'zgartirildi", AuditCategory.SETTINGS)
        return Response(serializer.data)


class SystemInfoView(APIView):
    """Versiya, yuklangan vaqt va server holati."""

    permission_classes = [require(Perm.VIEW_SYSTEM)]

    @extend_schema(tags=["system"], summary="Tizim ma'lumotlari", responses=SystemInfoSerializer)
    def get(self, request):
        now = timezone.now()
        deployments = list(Deployment.objects.all()[:10])
        started_at = build.started_at()
        data = {
            "version": build.app_version(),
            "commit": build.commit(),
            "built_at": build.built_at(),
            "deployed_at": deployments[0].deployed_at if deployments else None,
            "started_at": started_at,
            "uptime_seconds": max(0, int((now - started_at).total_seconds())),
            "server_time": now,
            "timezone": settings.TIME_ZONE,
            "environment": "development" if settings.DEBUG else "production",
            "python_version": platform.python_version(),
            "django_version": django.get_version(),
            "database": connection.vendor,
            "database_version": ".".join(str(part) for part in connection.get_database_version()),
            "counts": {
                "users": User.objects.count(),
                "directions": Direction.objects.count(),
                "tasks": Task.objects.count(),
                "documents": TaskDocument.objects.count(),
            },
            "deployments": deployments,
        }
        return Response(SystemInfoSerializer(data).data)


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(tags=["system"], summary="Holat tekshiruvi", responses={200: dict}, auth=[])
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return Response({"status": "ok"})
