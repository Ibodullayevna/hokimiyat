import uuid

import django_filters
from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.text import slugify
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenVerifyView

from apps.audit.models import AuditCategory
from apps.audit.services import log_action
from apps.core.exceptions import WorkflowError, WorkflowForbidden
from apps.core.permissions import (
    LOCKED_PERMISSIONS,
    PERMISSION_GROUPS,
    SENSITIVE_PERMISSIONS,
    IsTelegramBot,
    Perm,
    has_permission,
    require,
    users_with_permission,
)
from apps.organization.models import Mahalla, Organization
from apps.organization.scope import managed_direction, own_direction_ids, sees_district

from . import auth_services
from .access import check_role_change, check_user_change, ensure_can_manage
from .models import AccessRole, Delegation, RegistrationRequest, User
from .serializers import (
    AccessRoleSerializer,
    ChangePasswordSerializer,
    DelegationSerializer,
    LoginResponseSerializer,
    LoginSerializer,
    LogoutSerializer,
    MeSerializer,
    MeUpdateSerializer,
    OtpRequestResponseSerializer,
    OtpRequestSerializer,
    OtpVerifySerializer,
    PermissionGroupSerializer,
    RegistrationApproveSerializer,
    RegistrationRequestSerializer,
    SetPasswordSerializer,
    StaffAttachSerializer,
    TelegramLinkSerializer,
    TelegramLoginSerializer,
    UserCreateSerializer,
    UserImportSerializer,
    UserSerializer,
)


def client_ip(request):
    return request.META.get("REMOTE_ADDR")


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------
@extend_schema(
    tags=["auth"],
    request=OtpRequestSerializer,
    responses={200: OtpRequestResponseSerializer},
    summary="Web login 1-qadam: telefon raqamga SMS kod yuborish",
    description=(
        "Raqam tizimdagi xodimga tegishli bo'lsa, Eskiz orqali bir martalik kod yuboriladi. Hali kirmagan xodim "
        "kodni tasdiqlaganda avtomatik faollashadi, bloklangan xodimga kod yuborilmaydi. "
        "Javob raqam ro'yxatda bor-yo'qligidan qat'i nazar bir xil bo'ladi."
    ),
    auth=[],
)
class OtpRequestView(generics.GenericAPIView):
    serializer_class = OtpRequestSerializer
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp"

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(auth_services.request_otp(serializer.validated_data["phone"], client_ip(request)))


@extend_schema(
    tags=["auth"],
    request=OtpVerifySerializer,
    responses={200: LoginResponseSerializer},
    summary="Web login 2-qadam: SMS kodni tasdiqlash va JWT olish",
    auth=[],
)
class OtpVerifyView(generics.GenericAPIView):
    serializer_class = OtpVerifySerializer
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return Response(auth_services.verify_otp(data["phone"], data["code"], client_ip(request)))


@extend_schema(
    tags=["auth"],
    request=TelegramLoginSerializer,
    responses={200: LoginResponseSerializer},
    summary="Telegram Mini App orqali login (initData)",
    description=(
        "Mini ilova `Telegram.WebApp.initData` qatorini yuboradi. Imzo bot tokeni bilan tekshiriladi va "
        "Telegram ID ga bog'langan xodim profili uchun JWT qaytariladi. Bog'lanmagan bo'lsa 403 "
        "`telegram_not_linked` — foydalanuvchi botda telefon raqamini ulashishi kerak."
    ),
    auth=[],
)
class TelegramLoginView(generics.GenericAPIView):
    serializer_class = TelegramLoginSerializer
    authentication_classes = []
    permission_classes = [permissions.AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(auth_services.telegram_login(serializer.validated_data["init_data"], client_ip(request)))


@extend_schema(
    tags=["auth"],
    request=TelegramLinkSerializer,
    responses={200: UserSerializer},
    summary="Bot: Telegram hisobini telefon raqam orqali xodimga bog'lash (X-Bot-Secret)",
    description=(
        "Bot foydalanuvchidan `request_contact` tugmasi orqali raqam oladi va faqat "
        "`contact.user_id == from.id` bo'lganda (ya'ni o'z raqami) shu endpointni chaqiradi."
    ),
    auth=[],
)
class TelegramLinkView(generics.GenericAPIView):
    serializer_class = TelegramLinkSerializer
    authentication_classes = []
    permission_classes = [IsTelegramBot]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = auth_services.link_telegram_by_phone(data["telegram_id"], data["phone"])
        return Response(UserSerializer(user).data)


@extend_schema(
    tags=["auth"],
    responses=LoginResponseSerializer,
    summary="Login + parol (faqat AUTH_PASSWORD_LOGIN_ENABLED=true bo'lsa)",
)
class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request, *args, **kwargs):
        if not settings.AUTH_PASSWORD_LOGIN_ENABLED:
            raise WorkflowError("Parol bilan kirish o'chirilgan. SMS kod orqali kiring.", 403)
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            user = User.objects.get(pk=response.data["user"]["id"])
            log_action(user, "Tizimga kirdi (parol)", AuditCategory.AUTH, ip_address=client_ip(request))
        return response


@extend_schema(tags=["auth"], summary="Access tokenni yangilash")
class RefreshView(TokenRefreshView):
    pass


@extend_schema(tags=["auth"], summary="Tokenni tekshirish")
class VerifyView(TokenVerifyView):
    pass


@extend_schema(
    tags=["auth"],
    request=LogoutSerializer,
    responses={205: OpenApiResponse(description="Refresh token bekor qilindi")},
    summary="Logout (refresh tokenni bekor qilish)",
)
class LogoutView(generics.GenericAPIView):
    serializer_class = LogoutSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            token = RefreshToken(serializer.validated_data["refresh"])
            if str(token.get("user_id")) != str(request.user.pk):
                raise WorkflowError("Token boshqa foydalanuvchiga tegishli.")
            token.blacklist()
        except TokenError as exc:
            raise WorkflowError(str(exc)) from exc
        log_action(request.user, "Tizimdan chiqdi", AuditCategory.AUTH, ip_address=client_ip(request))
        return Response(status=status.HTTP_205_RESET_CONTENT)


@extend_schema_view(
    get=extend_schema(tags=["auth"], summary="Joriy foydalanuvchi", responses=MeSerializer),
    patch=extend_schema(
        tags=["auth"], summary="Profilni tahrirlash", request=MeUpdateSerializer, responses=MeSerializer
    ),
)
class MeView(generics.GenericAPIView):
    serializer_class = MeSerializer

    def get(self, request):
        return Response(MeSerializer(request.user).data)

    def patch(self, request):
        serializer = MeUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(MeSerializer(request.user).data)


@extend_schema(
    tags=["auth"],
    request=ChangePasswordSerializer,
    responses={204: OpenApiResponse(description="Parol o'zgartirildi")},
    summary="Parolni o'zgartirish",
)
class ChangePasswordView(generics.GenericAPIView):
    serializer_class = ChangePasswordSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        log_action(request.user, "Parol o'zgartirildi", AuditCategory.AUTH, ip_address=client_ip(request))
        return Response(status=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------
# These see every employee; CREATE_TASK alone only shows the creator's own direction.
USER_LIST_PERMISSIONS = (
    Perm.VIEW_USERS,
    Perm.MANAGE_USERS,
    Perm.MANAGE_DELEGATIONS,
    Perm.MANAGE_DIRECTIONS,
    Perm.MANAGE_MAHALLAS,
)


class CanReadUsers(permissions.BasePermission):
    """Read: anyone who has to pick an employee somewhere. Write: MANAGE_USERS."""

    def has_permission(self, request, view):
        allowed = [Perm.MANAGE_USERS, Perm.MANAGE_CABINET]
        if request.method in permissions.SAFE_METHODS:
            allowed = [*USER_LIST_PERMISSIONS, Perm.CREATE_TASK, Perm.MANAGE_CABINET]
        return any(has_permission(request.user, permission) for permission in allowed)


class UserFilter(django_filters.FilterSet):
    can_execute = django_filters.BooleanFilter(
        method="filter_can_execute", label="true — faqat topshiriq berish mumkin bo'lgan faol xodimlar"
    )

    class Meta:
        model = User
        fields = ["role", "direction", "mahalla", "organization", "is_active"]

    def filter_can_execute(self, queryset, name, value):
        executors = [user.pk for user in users_with_permission(Perm.ACCEPT_TASK)]
        return queryset.filter(pk__in=executors) if value else queryset.exclude(pk__in=executors)


@extend_schema_view(
    list=extend_schema(tags=["users"], summary="Xodimlar ro'yxati"),
    retrieve=extend_schema(tags=["users"], summary="Xodim ma'lumotlari"),
    create=extend_schema(tags=["users"], summary="Xodim qo'shish", responses=UserSerializer),
    update=extend_schema(tags=["users"], summary="Xodimni tahrirlash"),
    partial_update=extend_schema(tags=["users"], summary="Xodimni qisman tahrirlash"),
    destroy=extend_schema(tags=["users"], summary="Xodimni faolsizlantirish (soft delete)"),
)
class UserViewSet(viewsets.ModelViewSet):
    permission_classes = [CanReadUsers]
    filterset_class = UserFilter
    search_fields = ["full_name", "username", "phone", "telegram_id", "position"]
    ordering_fields = ["full_name", "role", "date_joined"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return User.objects.none()
        qs = User.objects.select_related("direction", "mahalla", "organization")
        user = self.request.user
        # A cabinet sees its own staff and the heads of the mahallas/organizations it works with.
        if not sees_district(user):
            own = own_direction_ids(user)
            mahallas = Mahalla.objects.filter(directions__in=own, manager__isnull=False)
            organizations = Organization.objects.filter(directions__in=own, head__isnull=False)
            qs = qs.filter(
                Q(direction_id__in=own)
                | Q(pk=user.pk)
                | Q(pk__in=mahallas.values("manager_id"))
                | Q(pk__in=organizations.values("head_id"))
            )
        return qs

    def get_serializer_context(self):
        context = super().get_serializer_context()
        user = self.request.user if self.request else None
        if user and user.is_authenticated and not sees_district(user):
            context["cabinet_ids"] = set(own_direction_ids(user))
            context["viewer_id"] = user.pk
        return context

    def _limit_to_cabinet(self, serializer):
        """A cabinet manager's changes always stay inside the own cabinet."""
        user = self.request.user
        if has_permission(user, Perm.MANAGE_USERS):
            return
        direction = managed_direction(user)
        data = serializer.validated_data
        if serializer.instance is None or data.get("direction") is not None:
            data["direction"] = direction
        for field in ("mahalla", "organization"):
            unit = data.get(field)
            if unit is not None and not unit.directions.filter(pk=direction.pk).exists():
                raise WorkflowForbidden(f"«{unit}» sizning kabinetingizga biriktirilmagan.")
        if serializer.instance is not None and data.keys() & {"telegram_id", "phone", "username", "password"}:
            changed = {
                key
                for key in data.keys() & {"telegram_id", "phone", "username"}
                if (data[key] or "") != (getattr(serializer.instance, key) or "")
            }
            if changed and serializer.instance.last_login:
                # Whoever controls the phone controls the account.
                raise WorkflowForbidden("Tizimga kirgan xodimning telefon va loginini administrator o'zgartiradi.")

    def get_serializer_class(self):
        if self.action == "create":
            return UserCreateSerializer
        return UserSerializer

    def perform_create(self, serializer):
        self._limit_to_cabinet(serializer)
        check_user_change(self.request.user, serializer.validated_data)
        user = serializer.save()
        log_action(
            self.request.user,
            "Xodim qo'shildi",
            AuditCategory.USER,
            description=user.full_name,
            reference=str(user.pk),
            direction=user.direction,
        )

    def perform_update(self, serializer):
        target = serializer.instance
        before_direction = target.direction
        self._limit_to_cabinet(serializer)
        check_user_change(self.request.user, serializer.validated_data, target)
        before = (target.role, set(target.extra_permissions), set(target.denied_permissions))
        user = serializer.save()
        access_changed = before != (user.role, set(user.extra_permissions), set(user.denied_permissions))
        description = user.full_name
        if access_changed:
            description += f": rol — {user.role_name}"
            if user.extra_permissions:
                description += f"; qo'shimcha: {', '.join(user.extra_permissions)}"
            if user.denied_permissions:
                description += f"; olib qo'yilgan: {', '.join(user.denied_permissions)}"
        log_action(
            self.request.user,
            "Xodim roli va ruxsatlari o'zgartirildi" if access_changed else "Xodim ma'lumotlari tahrirlandi",
            AuditCategory.USER,
            description=description,
            reference=str(user.pk),
            direction=user.direction or before_direction,
        )

    def perform_destroy(self, instance):
        if instance.pk == self.request.user.pk:
            raise WorkflowError("O'zingizni faolsizlantira olmaysiz.")
        ensure_can_manage(self.request.user, instance)
        instance.set_access(active=False, blocked=True)
        instance.save(update_fields=["is_active", "deactivated_at"])
        log_action(
            self.request.user,
            "Xodim faolsizlantirildi",
            AuditCategory.USER,
            description=instance.full_name,
            reference=str(instance.pk),
            direction=instance.direction,
        )

    @extend_schema(
        tags=["users"],
        request=StaffAttachSerializer,
        responses=UserSerializer,
        summary="Ro'yxatdagi xodimni telefon raqami orqali o'z kabinetiga biriktirish",
    )
    @action(detail=False, methods=["post"], permission_classes=[require(Perm.MANAGE_CABINET)])
    def attach(self, request):
        direction = managed_direction(request.user)
        serializer = StaffAttachSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        target = User.objects.filter(phone=data["phone"]).first()
        # One answer for "unknown" and "belongs to another cabinet": staff of others is not disclosed.
        if target is None or target.is_blocked or (target.direction_id and target.direction_id != direction.pk):
            raise WorkflowError("Bu raqamli bo'sh xodim topilmadi yoki u boshqa kabinetga biriktirilgan.", 404)
        with transaction.atomic():
            target.direction = direction
            changes = {"role": data["role"]} if data.get("role") else {}
            if changes and not AccessRole.objects.filter(code=data["role"]).exists():
                raise WorkflowError("Bunday rol mavjud emas.")
            check_user_change(request.user, changes, target)
            target.role = changes.get("role", target.role)
            target.position = data.get("position", target.position)
            target.save()
        log_action(
            request.user,
            "Xodim kabinetga biriktirildi",
            AuditCategory.USER,
            description=target.full_name,
            reference=str(target.pk),
            direction=direction,
        )
        return Response(UserSerializer(target).data)

    @extend_schema(tags=["users"], request=None, responses={204: None}, summary="Xodimni o'z kabinetidan ajratish")
    @action(detail=True, methods=["post"], permission_classes=[require(Perm.MANAGE_CABINET)])
    def detach(self, request, pk=None):
        target = self.get_object()
        if target.pk == request.user.pk:
            raise WorkflowError("O'zingizni kabinetdan ajrata olmaysiz.")
        direction = managed_direction(request.user)
        ensure_can_manage(request.user, target)
        if target.direction_id != direction.pk:
            raise WorkflowForbidden("Bu xodim sizning kabinetingizga biriktirilmagan.")
        if target.assigned_tasks.filter(direction=direction).exclude(status__in=["COMPLETED", "CANCELLED"]).exists():
            raise WorkflowError("Xodimda yakunlanmagan topshiriqlar bor. Avval ularni yakunlang yoki bekor qiling.")
        with transaction.atomic():
            target.direction = None
            target.save(update_fields=["direction"])
            Mahalla.objects.filter(manager=target, directions=direction).update(manager=None)
            Organization.objects.filter(head=target, directions=direction).update(head=None)
        log_action(
            request.user,
            "Xodim kabinetdan ajratildi",
            AuditCategory.USER,
            description=target.full_name,
            reference=str(target.pk),
            direction=direction,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        tags=["users"],
        request=SetPasswordSerializer,
        responses={204: OpenApiResponse(description="Parol o'rnatildi")},
        summary="Xodimga parol o'rnatish (admin)",
    )
    @action(detail=True, methods=["post"], url_path="set-password", permission_classes=[require(Perm.MANAGE_USERS)])
    def set_password(self, request, pk=None):
        target = self.get_object()
        ensure_can_manage(request.user, target)
        serializer = SetPasswordSerializer(data=request.data, context={"target_user": target})
        serializer.is_valid(raise_exception=True)
        target.set_password(serializer.validated_data["password"])
        target.save(update_fields=["password"])
        log_action(
            request.user,
            "Xodim paroli o'rnatildi",
            AuditCategory.USER,
            description=target.full_name,
            reference=str(target.pk),
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(
        tags=["users"],
        request=UserImportSerializer,
        responses=UserSerializer(many=True),
        summary="Xodimlarni ommaviy import qilish",
    )
    @action(detail=False, methods=["post"], url_path="import", permission_classes=[require(Perm.MANAGE_USERS)])
    def import_users(self, request):
        serializer = UserImportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        for item in serializer.validated_data["employees"]:
            check_user_change(request.user, item)
        with transaction.atomic():
            created = [UserCreateSerializer().create(item) for item in serializer.validated_data["employees"]]
        log_action(request.user, "Xodimlar import qilindi", AuditCategory.USER, description=f"{len(created)} ta xodim")
        return Response(UserSerializer(created, many=True).data, status=status.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# Roles and permissions
# ---------------------------------------------------------------------------
@extend_schema_view(
    list=extend_schema(tags=["roles"], summary="Rollar va ularning ruxsatlari"),
    retrieve=extend_schema(tags=["roles"], summary="Rol"),
    create=extend_schema(tags=["roles"], summary="Yangi rol yaratish"),
    update=extend_schema(tags=["roles"], summary="Rolni tahrirlash"),
    partial_update=extend_schema(tags=["roles"], summary="Rolni qisman tahrirlash"),
    destroy=extend_schema(tags=["roles"], summary="Rolni o'chirish (tizim rollari va band rollar o'chirilmaydi)"),
)
class AccessRoleViewSet(viewsets.ModelViewSet):
    """Dinamik rollar. O'qish — barcha foydalanuvchilar; yozish — MANAGE_ROLES."""

    queryset = AccessRole.objects.all()
    serializer_class = AccessRoleSerializer
    permission_classes = [require(Perm.MANAGE_ROLES, read_any=True)]
    search_fields = ["name", "code"]
    ordering_fields = ["name", "created_at"]

    def _log(self, action_name, role, description=""):
        log_action(
            self.request.user,
            action_name,
            AuditCategory.USER,
            description=description or f"{role.name}: {', '.join(role.permissions) or 'ruxsatsiz'}",
            reference=role.code,
        )

    def perform_create(self, serializer):
        code = slugify(serializer.validated_data["name"]).upper().replace("-", "_")[:50]
        if not code or AccessRole.objects.filter(code=code).exists():
            code = f"{code or 'ROLE'}_{uuid.uuid4().hex[:6].upper()}"
        self._log("Rol yaratildi", serializer.save(code=code))

    def perform_update(self, serializer):
        role = serializer.instance
        before = set(role.permissions)
        permissions_after = serializer.validated_data.get("permissions", role.permissions)
        check_role_change(self.request.user, role, permissions_after)
        role = serializer.save()
        added, removed = sorted(set(role.permissions) - before), sorted(before - set(role.permissions))
        changes = [f"+{code}" for code in added] + [f"-{code}" for code in removed]
        self._log("Rol tahrirlandi", role, f"{role.name}: {', '.join(changes)}" if changes else role.name)

    def perform_destroy(self, instance):
        if instance.is_system:
            raise WorkflowError("Tizim rolini o'chirib bo'lmaydi.")
        count = User.objects.filter(role=instance.code).count()
        if count:
            raise WorkflowError(f"Rol {count} ta xodimga berilgan. Avval ularga boshqa rol tanlang.", 409)
        self._log("Rol o'chirildi", instance, instance.name)
        instance.delete()


@extend_schema(tags=["roles"], responses=PermissionGroupSerializer(many=True), summary="Ruxsatlar katalogi")
class PermissionCatalogueView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(
            [
                {
                    "group": title,
                    "permissions": [
                        {
                            "code": item.code,
                            "label": item.label,
                            "description": item.description,
                            "sensitive": item.code in SENSITIVE_PERMISSIONS,
                            "locked_for": [role for role, codes in LOCKED_PERMISSIONS.items() if item.code in codes],
                        }
                        for item in items
                    ],
                }
                for title, items in PERMISSION_GROUPS
            ]
        )


# ---------------------------------------------------------------------------
# Delegations
# ---------------------------------------------------------------------------
@extend_schema_view(
    list=extend_schema(tags=["delegations"], summary="Vakolatlar ro'yxati"),
    retrieve=extend_schema(tags=["delegations"], summary="Vakolat"),
    create=extend_schema(tags=["delegations"], summary="Vakolat berish (admin)"),
)
class DelegationViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet
):
    serializer_class = DelegationSerializer
    filterset_fields = ["owner", "substitute"]
    ordering_fields = ["created_at", "start", "end"]

    def get_permissions(self):
        if self.action in {"create", "revoke"}:
            return [require(Perm.MANAGE_DELEGATIONS)()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Delegation.objects.none()
        qs = Delegation.objects.select_related("owner", "substitute", "created_by")
        user = self.request.user
        if not has_permission(user, Perm.MANAGE_DELEGATIONS):
            qs = qs.filter(Q(owner=user) | Q(substitute=user))
        active = self.request.query_params.get("active")
        if active in {"true", "1"}:
            now = timezone.now()
            qs = qs.filter(revoked_at__isnull=True, start__lte=now, end__gt=now)
        return qs

    def perform_create(self, serializer):
        actor = self.request.user
        if serializer.validated_data["substitute"].pk == actor.pk and not has_permission(actor, Perm.MANAGE_ROLES):
            raise WorkflowForbidden("O'zingizga vakolat bera olmaysiz.")
        delegation = serializer.save(created_by=actor)
        log_action(
            self.request.user,
            "Vakolat berildi",
            AuditCategory.DELEGATION,
            description=f"{delegation.owner} → {delegation.substitute}: {delegation.reason}",
            reference=str(delegation.pk),
        )

    @extend_schema(tags=["delegations"], request=None, responses=DelegationSerializer, summary="Vakolatni bekor qilish")
    @action(detail=True, methods=["post"])
    def revoke(self, request, pk=None):
        delegation = self.get_object()
        if delegation.revoked_at:
            raise WorkflowError("Vakolat allaqachon bekor qilingan.")
        delegation.revoked_at = timezone.now()
        delegation.save(update_fields=["revoked_at", "updated_at"])
        log_action(
            request.user,
            "Vakolat bekor qilindi",
            AuditCategory.DELEGATION,
            description=str(delegation),
            reference=str(delegation.pk),
        )
        return Response(DelegationSerializer(delegation).data)


# ---------------------------------------------------------------------------
# Telegram registration requests
# ---------------------------------------------------------------------------
@extend_schema_view(
    list=extend_schema(tags=["registration"], summary="Telegram ro'yxatdan o'tish so'rovlari"),
    retrieve=extend_schema(tags=["registration"], summary="So'rov"),
    create=extend_schema(
        tags=["registration"],
        summary="Telegram botdan so'rov yuborish (X-Bot-Secret sarlavhasi bilan)",
        auth=[],
    ),
)
class RegistrationRequestViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet
):
    queryset = RegistrationRequest.objects.select_related("employee")
    serializer_class = RegistrationRequestSerializer
    filterset_fields = ["status"]
    search_fields = ["full_name", "phone", "telegram_id"]

    def get_permissions(self):
        if self.action == "create":
            return [IsTelegramBot()]
        return [require(Perm.MANAGE_USERS)()]

    def perform_create(self, serializer):
        telegram_id = serializer.validated_data["telegram_id"]
        if RegistrationRequest.objects.filter(
            telegram_id=telegram_id, status=RegistrationRequest.Status.PENDING
        ).exists():
            raise WorkflowError("Ushbu Telegram foydalanuvchisi uchun so'rov allaqachon mavjud.")
        if User.objects.filter(telegram_id=telegram_id).exists():
            raise WorkflowError("Ushbu Telegram foydalanuvchisi allaqachon ro'yxatdan o'tgan.")
        serializer.save()

    @extend_schema(
        tags=["registration"],
        request=RegistrationApproveSerializer,
        responses=RegistrationRequestSerializer,
        summary="So'rovni tasdiqlash, xodimga bog'lash va uni faollashtirish",
    )
    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        registration = self.get_object()
        if registration.status != RegistrationRequest.Status.PENDING:
            raise WorkflowError("So'rov allaqachon ko'rib chiqilgan.")
        serializer = RegistrationApproveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        employee = serializer.validated_data["employee"]
        ensure_can_manage(request.user, employee)
        if employee.telegram_id and employee.telegram_id != registration.telegram_id:
            raise WorkflowError("Xodim boshqa Telegram hisobiga bog'langan.")
        if User.objects.filter(telegram_id=registration.telegram_id).exclude(pk=employee.pk).exists():
            raise WorkflowError("Telegram hisobi boshqa xodimga bog'langan.")
        activated = not employee.is_active
        with transaction.atomic():
            employee.telegram_id = registration.telegram_id
            employee.set_access(active=True)
            phone_free = not User.objects.filter(phone=registration.phone).exclude(pk=employee.pk).exists()
            if not employee.phone and phone_free:
                employee.phone = registration.phone
            employee.save(update_fields=["telegram_id", "phone", "is_active", "deactivated_at"])
            registration.status = RegistrationRequest.Status.APPROVED
            registration.employee = employee
            registration.processed_by = request.user
            registration.processed_at = timezone.now()
            registration.save()
        log_action(
            request.user,
            "Telegram so'rovi tasdiqlandi",
            AuditCategory.USER,
            description=f"{registration.full_name} → {employee.full_name}"
            + (" (faollashtirildi)" if activated else ""),
            reference=str(registration.pk),
        )
        return Response(RegistrationRequestSerializer(registration).data)

    @extend_schema(
        tags=["registration"], request=None, responses=RegistrationRequestSerializer, summary="So'rovni rad etish"
    )
    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        registration = self.get_object()
        if registration.status != RegistrationRequest.Status.PENDING:
            raise WorkflowError("So'rov allaqachon ko'rib chiqilgan.")
        registration.status = RegistrationRequest.Status.REJECTED
        registration.processed_by = request.user
        registration.processed_at = timezone.now()
        registration.save()
        log_action(
            request.user,
            "Telegram so'rovi rad etildi",
            AuditCategory.USER,
            description=registration.full_name,
            reference=str(registration.pk),
        )
        return Response(RegistrationRequestSerializer(registration).data)
