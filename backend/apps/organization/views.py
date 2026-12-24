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
    """Yo'nalishlar. O'qish — barcha foydalanuvchilar; yozish — MANAGE_DIRECTIONS."""

    queryset = Direction.objects.select_related("deputy")
    serializer_class = DirectionSerializer
    permission_classes = [require(Perm.MANAGE_DIRECTIONS, read_any=True)]
    search_fields = ["name", "code"]
    ordering_fields = ["name", "code", "created_at"]
    audit_label = "Yo'nalish"

    def _attach_deputy(self, direction):
        # A deputy without a direction could not see the tasks they are responsible for.
        deputy = direction.deputy
        if deputy and deputy.direction_id is None:
            deputy.direction = direction
            deputy.save(update_fields=["direction"])

    def perform_create(self, serializer):
        super().perform_create(serializer)
        self._attach_deputy(serializer.instance)

    def perform_update(self, serializer):
        super().perform_update(serializer)
        self._attach_deputy(serializer.instance)


class MahallaViewSet(AuditedModelViewSet):
    """Mahallalar. O'qish — barcha foydalanuvchilar; yozish — MANAGE_MAHALLAS."""

    def _sync_manager(self, mahalla):
        # A manager runs one mahalla: free their previous one and record their mahalla.
        if mahalla.manager_id:
            Mahalla.objects.filter(manager_id=mahalla.manager_id).exclude(pk=mahalla.pk).update(manager=None)
            type(mahalla.manager).objects.filter(pk=mahalla.manager_id).update(mahalla=mahalla)

    def perform_create(self, serializer):
        super().perform_create(serializer)
        self._sync_manager(serializer.instance)

    def perform_update(self, serializer):
        super().perform_update(serializer)
        self._sync_manager(serializer.instance)

    queryset = Mahalla.objects.select_related("manager")
    serializer_class = MahallaSerializer
    permission_classes = [require(Perm.MANAGE_MAHALLAS, read_any=True)]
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
