from django.db import connection
from drf_spectacular.utils import extend_schema
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.audit.models import AuditCategory
from apps.audit.services import log_action

from .models import PlatformSettings
from .permissions import ROLE_PERMISSIONS, Perm, Role, require
from .serializers import PlatformSettingsSerializer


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


class RolesView(APIView):
    """Rollar va ularning ruxsatlari matritsasi."""

    @extend_schema(tags=["settings"], summary="Rollar va ruxsatlar", responses={200: dict})
    def get(self, request):
        return Response(
            [{"role": role.value, "label": role.label, "permissions": sorted(ROLE_PERMISSIONS[role])} for role in Role]
        )


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    @extend_schema(tags=["system"], summary="Holat tekshiruvi", responses={200: dict}, auth=[])
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        return Response({"status": "ok"})
