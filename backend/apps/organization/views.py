from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.audit.models import AuditCategory
from apps.audit.services import log_action
from apps.core.exceptions import WorkflowError, WorkflowForbidden
from apps.core.permissions import Perm, has_permission, require

from . import scope
from .models import Direction, Mahalla, Organization, TelegramGroup
from .serializers import (
    ArchiveGroupSerializer,
    DirectionSerializer,
    GroupClaimSerializer,
    MahallaSerializer,
    OrganizationSerializer,
    TelegramGroupSerializer,
    UnitNameSerializer,
)


class AuditedModelViewSet(viewsets.ModelViewSet):
    audit_category: str = AuditCategory.SETTINGS
    audit_label: str = "Obyekt"

    def audit_direction(self, instance):
        return None

    def _log(self, what: str, instance, description: str | None = None):
        log_action(
            self.request.user,
            f"{self.audit_label} {what}",
            self.audit_category,
            description=str(instance) if description is None else description,
            reference=str(instance.pk),
            direction=self.audit_direction(instance),
        )

    def perform_create(self, serializer):
        self._log("yaratildi", serializer.save())

    def perform_update(self, serializer):
        self._log("tahrirlandi", serializer.save())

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
    """Yo'nalishlar (o'rinbosar kabinetlari). Yozish — MANAGE_DIRECTIONS; boshqalar faqat o'zinikini ko'radi."""

    serializer_class = DirectionSerializer
    permission_classes = [require(Perm.MANAGE_DIRECTIONS, read_any=True)]
    search_fields = ["name", "code"]
    ordering_fields = ["name", "code", "created_at"]
    audit_label = "Yo'nalish"

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Direction.objects.none()
        return scope.visible_directions(self.request.user).select_related("deputy")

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

    @extend_schema(
        request=ArchiveGroupSerializer, responses=DirectionSerializer, summary="Kabinetning arxiv guruhini tanlash"
    )
    @action(detail=False, methods=["post"], url_path="archive-group", permission_classes=[require(Perm.MANAGE_CABINET)])
    def archive_group(self, request):
        direction = scope.managed_direction(request.user)
        serializer = ArchiveGroupSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        group = serializer.validated_data["group"]
        if group is not None and group.direction_id != direction.pk:
            raise ValidationError({"group": "Guruh sizning kabinetingizga biriktirilmagan."})
        direction.archive_group = group
        direction.save(update_fields=["archive_group", "updated_at"])
        log_action(
            request.user,
            "Arxiv guruhi o'zgartirildi",
            AuditCategory.GROUP,
            description=str(group or "tanlanmagan"),
            direction=direction,
        )
        return Response(DirectionSerializer(direction).data)


class CabinetUnitViewSet(AuditedModelViewSet):
    """Mahalla and organization: administrators manage all, a cabinet manager only their own.

    A unit may serve several cabinets. A cabinet manager attaches and detaches it for their
    own cabinet, and edits it only while no other cabinet uses it.
    """

    person_field: str

    def visible(self):
        raise NotImplementedError

    def get_queryset(self):
        model = self.serializer_class.Meta.model
        if getattr(self, "swagger_fake_view", False):
            return model.objects.none()
        return self.visible().select_related(self.person_field).prefetch_related("directions")

    def get_serializer_context(self):
        context = super().get_serializer_context()
        user = self.request.user if self.request else None
        if user and user.is_authenticated and not scope.sees_district(user):
            context["direction_ids"] = {str(pk) for pk in scope.own_direction_ids(user)}
        return context

    def audit_direction(self, instance):
        return None if self._full_manager() else scope.managed_direction(self.request.user)

    def _full_manager(self) -> bool:
        return has_permission(self.request.user, Perm.MANAGE_MAHALLAS)

    def _check_person(self, person, direction):
        if person and not self._full_manager() and person.direction_id != direction.pk:
            raise WorkflowForbidden("Faqat o'z kabinetingiz xodimini mas'ul qilib belgilaysiz.")

    def _sync_person(self, unit):
        raise NotImplementedError

    def perform_create(self, serializer):
        person = serializer.validated_data.get(self.person_field)
        if not self._full_manager():
            direction = scope.managed_direction(self.request.user)
            self._check_person(person, direction)
            serializer.validated_data["directions"] = [direction]
        super().perform_create(serializer)
        self._sync_person(serializer.instance)

    def perform_update(self, serializer):
        if not self._full_manager():
            direction = scope.managed_direction(self.request.user)
            self._ensure_only_own(serializer.instance, direction)
            serializer.validated_data.pop("directions", None)
            person = serializer.validated_data.get(self.person_field)
            if person and person.pk != getattr(serializer.instance, f"{self.person_field}_id"):
                self._check_person(person, direction)
        super().perform_update(serializer)
        self._sync_person(serializer.instance)

    @staticmethod
    def _ensure_only_own(unit, direction):
        if {item.pk for item in unit.directions.all()} != {direction.pk}:
            raise WorkflowForbidden(
                "Bu yozuvdan boshqa kabinet ham foydalanadi. Uni faqat administrator o'zgartira oladi."
            )

    def destroy(self, request, *args, **kwargs):
        if not self._full_manager():
            raise WorkflowForbidden("O'chirish o'rniga kabinetingizdan ajrating.")
        return super().destroy(request, *args, **kwargs)

    @extend_schema(responses=UnitNameSerializer(many=True), summary="Kabinetga biriktirish mumkin bo'lganlar (nomi)")
    @action(detail=False, methods=["get"], permission_classes=[require(Perm.MANAGE_CABINET)])
    def available(self, request):
        direction = scope.managed_direction(request.user)
        model = self.serializer_class.Meta.model
        units = model.objects.filter(active=True).exclude(directions=direction).order_by("name")
        return Response(UnitNameSerializer(units, many=True).data)

    @extend_schema(request=None, summary="O'z kabinetiga biriktirish")
    @action(detail=True, methods=["post"], permission_classes=[require(Perm.MANAGE_CABINET)])
    def attach(self, request, pk=None):
        direction = scope.managed_direction(request.user)
        unit = get_object_or_404(self.serializer_class.Meta.model, pk=pk, active=True)
        unit.directions.add(direction)
        self._log("kabinetga biriktirildi", unit)
        return Response(self.get_serializer(unit).data)

    @extend_schema(request=None, responses={204: None}, summary="O'z kabinetidan ajratish")
    @action(detail=True, methods=["post"], permission_classes=[require(Perm.MANAGE_CABINET)])
    def detach(self, request, pk=None):
        direction = scope.managed_direction(request.user)
        unit = get_object_or_404(self.serializer_class.Meta.model, pk=pk, directions=direction)
        unit.directions.remove(direction)
        self._log("kabinetdan ajratildi", unit)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MahallaViewSet(CabinetUnitViewSet):
    """Mahallalar. Yozish — MANAGE_MAHALLAS (hammasi) yoki MANAGE_CABINET (o'z kabineti)."""

    serializer_class = MahallaSerializer
    permission_classes = [require(Perm.MANAGE_MAHALLAS, Perm.MANAGE_CABINET, read_any=True)]
    filterset_fields = ["active", "manager", "directions"]
    search_fields = ["name"]
    ordering_fields = ["name", "created_at"]
    audit_category = AuditCategory.MAHALLA
    audit_label = "Mahalla"
    person_field = "manager"

    def visible(self):
        return scope.visible_mahallas(self.request.user)

    def _sync_person(self, mahalla):
        # A manager runs one mahalla: free their previous one and record their mahalla.
        if mahalla.manager_id:
            Mahalla.objects.filter(manager_id=mahalla.manager_id).exclude(pk=mahalla.pk).update(manager=None)
            type(mahalla.manager).objects.filter(pk=mahalla.manager_id).update(mahalla=mahalla)


class OrganizationViewSet(CabinetUnitViewSet):
    """Tashkilotlar. Yozish — MANAGE_MAHALLAS (hammasi) yoki MANAGE_CABINET (o'z kabineti)."""

    serializer_class = OrganizationSerializer
    permission_classes = [require(Perm.MANAGE_MAHALLAS, Perm.MANAGE_CABINET, read_any=True)]
    filterset_fields = ["active", "kind", "head", "directions"]
    search_fields = ["name"]
    ordering_fields = ["name", "created_at"]
    audit_label = "Tashkilot"
    person_field = "head"

    def visible(self):
        return scope.visible_organizations(self.request.user)

    def _sync_person(self, organization):
        if organization.head_id:
            Organization.objects.filter(head_id=organization.head_id).exclude(pk=organization.pk).update(head=None)
            type(organization.head).objects.filter(pk=organization.head_id).update(organization=organization)


class TelegramGroupViewSet(AuditedModelViewSet):
    """Telegram ishchi guruhlari. MANAGE_CABINET egasi faqat o'z kabineti guruhlarini boshqaradi."""

    serializer_class = TelegramGroupSerializer
    permission_classes = [require(Perm.MANAGE_GROUPS, Perm.MANAGE_CABINET, read_any=True)]
    filterset_fields = ["status", "direction", "mahalla", "organization"]
    search_fields = ["name", "telegram_id"]
    ordering_fields = ["name", "created_at", "status"]
    audit_category = AuditCategory.GROUP
    audit_label = "Guruh"

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return TelegramGroup.objects.none()
        return scope.visible_groups(self.request.user).select_related("direction", "mahalla", "organization")

    def audit_direction(self, instance):
        return instance.direction

    def _full_manager(self) -> bool:
        return has_permission(self.request.user, Perm.MANAGE_GROUPS)

    @staticmethod
    def _check_unit(direction, unit):
        if unit is not None and not unit.directions.filter(pk=direction.pk).exists():
            raise WorkflowForbidden(f"«{unit}» sizning kabinetingizga biriktirilmagan.")

    def perform_create(self, serializer):
        if not self._full_manager():
            raise WorkflowForbidden("Avval botni guruhga qo'shing, keyin guruh ID raqami orqali biriktiring.")
        super().perform_create(serializer)

    def perform_update(self, serializer):
        if not self._full_manager():
            direction = scope.managed_direction(self.request.user)
            if serializer.instance.direction_id != direction.pk:
                raise WorkflowForbidden("Guruh sizning kabinetingizga biriktirilmagan.")
            data = serializer.validated_data
            data.pop("telegram_id", None)
            # May be released (null), but never handed to another cabinet.
            if data.get("direction") is not None:
                data["direction"] = direction
            for field in ("mahalla", "organization"):
                self._check_unit(direction, data.get(field))
        super().perform_update(serializer)

    def destroy(self, request, *args, **kwargs):
        if not self._full_manager():
            raise WorkflowForbidden("Guruhni o'chirib bo'lmaydi, uni kabinetingizdan ajrating.")
        return super().destroy(request, *args, **kwargs)

    @extend_schema(
        request=GroupClaimSerializer,
        responses=TelegramGroupSerializer,
        summary="Guruhni ID raqami orqali o'z kabinetiga biriktirish",
    )
    @action(detail=False, methods=["post"], permission_classes=[require(Perm.MANAGE_CABINET)])
    def claim(self, request):
        direction = scope.managed_direction(request.user)
        serializer = GroupClaimSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        mahalla, organization = data.get("mahalla"), data.get("organization")
        for unit in (mahalla, organization):
            self._check_unit(direction, unit)
        with transaction.atomic():
            group = TelegramGroup.objects.select_for_update().filter(telegram_id=data["telegram_id"].strip()).first()
            # The same answer for "unknown" and "taken": other cabinets' groups are not disclosed.
            if group is None or (group.direction_id and group.direction_id != direction.pk):
                raise WorkflowError(
                    "Guruh topilmadi yoki boshqa kabinetga biriktirilgan. Bot guruhga qo'shilganini tekshiring.", 404
                )
            if group.status == TelegramGroup.Status.DISABLED:
                raise WorkflowError("Bot bu guruhdan chiqarilgan. Uni guruhga qayta qo'shing.")
            group.direction, group.mahalla, group.organization = direction, mahalla, organization
            group.status = TelegramGroup.Status.ACTIVE
            group.monitoring = data.get("monitoring", group.monitoring)
            group.save()
        self._log("kabinetga biriktirildi", group)
        return Response(TelegramGroupSerializer(group).data)
