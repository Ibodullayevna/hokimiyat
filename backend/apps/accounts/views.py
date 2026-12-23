from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from drf_spectacular.utils import OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView, TokenVerifyView

from apps.audit.models import AuditCategory
from apps.audit.services import log_action
from apps.core.exceptions import WorkflowError
from apps.core.permissions import IsAdminRole, IsTelegramBot, Perm, Role, require

from . import auth_services
from .models import Delegation, RegistrationRequest, User
from .serializers import (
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
    RegistrationApproveSerializer,
    RegistrationRequestSerializer,
    SetPasswordSerializer,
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
class CanReadUsers(permissions.BasePermission):
    """List/read: VIEW_USERS or CREATE_TASK (task creators pick executors)."""

    def has_permission(self, request, view):
        from apps.core.permissions import has_permission

        if request.method in permissions.SAFE_METHODS:
            return has_permission(request.user, Perm.VIEW_USERS) or has_permission(request.user, Perm.CREATE_TASK)
        return has_permission(request.user, Perm.MANAGE_USERS)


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
    filterset_fields = ["role", "direction", "mahalla", "is_active"]
    search_fields = ["full_name", "username", "phone", "telegram_id", "position"]
    ordering_fields = ["full_name", "role", "date_joined"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return User.objects.none()
        qs = User.objects.select_related("direction", "mahalla")
        user = self.request.user
        # Deputies only see employees of their own direction.
        if user.role == Role.DEPUTY:
            qs = qs.filter(Q(direction_id=user.direction_id) | Q(pk=user.pk))
        return qs

    def get_serializer_class(self):
        if self.action == "create":
            return UserCreateSerializer
        return UserSerializer

    def perform_create(self, serializer):
        user = serializer.save()
        log_action(
            self.request.user, "Xodim qo'shildi", AuditCategory.USER, description=user.full_name, reference=str(user.pk)
        )

    def perform_update(self, serializer):
        user = serializer.save()
        log_action(
            self.request.user,
            "Xodim ma'lumotlari tahrirlandi",
            AuditCategory.USER,
            description=user.full_name,
            reference=str(user.pk),
        )

    def perform_destroy(self, instance):
        if instance.pk == self.request.user.pk:
            raise WorkflowError("O'zingizni faolsizlantira olmaysiz.")
        instance.set_access(active=False, blocked=True)
        instance.save(update_fields=["is_active", "deactivated_at"])
        log_action(
            self.request.user,
            "Xodim faolsizlantirildi",
            AuditCategory.USER,
            description=instance.full_name,
            reference=str(instance.pk),
        )

    @extend_schema(
        tags=["users"],
        request=SetPasswordSerializer,
        responses={204: OpenApiResponse(description="Parol o'rnatildi")},
        summary="Xodimga parol o'rnatish (admin)",
    )
    @action(detail=True, methods=["post"], url_path="set-password", permission_classes=[IsAdminRole])
    def set_password(self, request, pk=None):
        target = self.get_object()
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
        with transaction.atomic():
            created = [UserCreateSerializer().create(item) for item in serializer.validated_data["employees"]]
        log_action(request.user, "Xodimlar import qilindi", AuditCategory.USER, description=f"{len(created)} ta xodim")
        return Response(UserSerializer(created, many=True).data, status=status.HTTP_201_CREATED)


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
            return [IsAdminRole()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Delegation.objects.none()
        qs = Delegation.objects.select_related("owner", "substitute", "created_by")
        user = self.request.user
        if user.role != Role.ADMIN:
            qs = qs.filter(Q(owner=user) | Q(substitute=user))
        active = self.request.query_params.get("active")
        if active in {"true", "1"}:
            now = timezone.now()
            qs = qs.filter(revoked_at__isnull=True, start__lte=now, end__gt=now)
        return qs

    def perform_create(self, serializer):
        delegation = serializer.save(created_by=self.request.user)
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
        return [IsAdminRole()]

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
