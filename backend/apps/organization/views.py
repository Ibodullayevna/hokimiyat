from django.db.models.deletion import ProtectedError
from rest_framework import status, viewsets
from rest_framework.response import Response

from apps.audit.models import AuditCategory
from apps.audit.services import log_action
from apps.core.permissions import Perm, require

from .models import Direction, Mahalla, TelegramGroup
from .serializers import DirectionSerializer, MahallaSerializer, TelegramGroupSerializer


class AuditedModelViewSet(viewsets.ModelViewSet):
    audit_category: str = AuditCategory.SETTINGS
    audit_label: str = "Obyekt"

    def perform_create(self, serializer):
        instance = serializer.save()
        log_action(
            self.request.user,
            f"{self.audit_label} yaratildi",
            self.audit_category,
            description=str(instance),
            reference=str(instance.pk),
        )

    def perform_update(self, serializer):
        instance = serializer.save()
        log_action(
            self.request.user,
            f"{self.audit_label} tahrirlandi",
            self.audit_category,
            description=str(instance),
            reference=str(instance.pk),
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        label = str(instance)
        try:
            instance.delete()
        except ProtectedError:
            return Response(
                {"detail": "Obyekt boshqa yozuvlarda ishlatilmoqda, o'chirib bo'lmaydi."},
                status=status.HTTP_409_CONFLICT,
            )
        log_action(
            request.user,
            f"{self.audit_label} o'chirildi",
            self.audit_category,
            description=label,
            reference=str(kwargs.get("pk")),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class DirectionViewSet(AuditedModelViewSet):
    """Yo'nalishlar. O'qish — barcha foydalanuvchilar; yozish — administrator."""

    queryset = Direction.objects.select_related("deputy")
    serializer_class = DirectionSerializer
    permission_classes = [require(Perm.MANAGE_SETTINGS, read_any=True)]
    search_fields = ["name", "code"]
    ordering_fields = ["name", "code", "created_at"]
    audit_label = "Yo'nalish"


class MahallaViewSet(AuditedModelViewSet):
    """Mahallalar. O'qish — barcha foydalanuvchilar; yozish — administrator."""

    queryset = Mahalla.objects.select_related("manager")
    serializer_class = MahallaSerializer
    permission_classes = [require(Perm.MANAGE_SETTINGS, read_any=True)]
    filterset_fields = ["active", "manager"]
    search_fields = ["name"]
    ordering_fields = ["name", "created_at"]
    audit_category = AuditCategory.MAHALLA
    audit_label = "Mahalla"


class TelegramGroupViewSet(AuditedModelViewSet):
    """Telegram ishchi guruhlari."""

    queryset = TelegramGroup.objects.select_related("direction", "mahalla")
    serializer_class = TelegramGroupSerializer
    permission_classes = [require(Perm.MANAGE_GROUPS, read_any=True)]
    filterset_fields = ["status", "direction", "mahalla"]
    search_fields = ["name", "telegram_id"]
    ordering_fields = ["name", "created_at", "status"]
    audit_category = AuditCategory.GROUP
    audit_label = "Guruh"
