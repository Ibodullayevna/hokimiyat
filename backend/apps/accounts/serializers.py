import uuid

from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from apps.core.permissions import (
    PERMISSION_CHOICES,
    Perm,
    combine,
    effective_permissions,
    role_permission_map,
)

from .access import clean_permissions
from .models import AccessRole, Delegation, RegistrationRequest, User
from .phone import normalize_phone


class PhoneField(serializers.CharField):
    """Accepts any common Uzbek format and returns ``+998XXXXXXXXX``."""

    def __init__(self, **kwargs):
        kwargs.setdefault("max_length", 32)
        kwargs.setdefault("help_text", "Masalan: +998901234567")
        super().__init__(**kwargs)

    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        if not value:
            return value
        try:
            return normalize_phone(value)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc


class PermissionListField(serializers.ListField):
    """List of permission codes from the catalogue."""

    child = serializers.ChoiceField(choices=PERMISSION_CHOICES)

    def to_internal_value(self, data):
        return clean_permissions(super().to_internal_value(data))


class AccessRoleSerializer(serializers.ModelSerializer):
    permissions = PermissionListField()
    users_count = serializers.SerializerMethodField(help_text="Shu roldagi xodimlar soni")

    class Meta:
        model = AccessRole
        fields = [
            "id",
            "code",
            "name",
            "description",
            "permissions",
            "is_system",
            "users_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "code", "is_system", "created_at", "updated_at"]

    def get_users_count(self, obj) -> int:
        return User.objects.filter(role=obj.code).count()

    def validate_name(self, value):
        if AccessRole.objects.filter(name__iexact=value).exclude(pk=getattr(self.instance, "pk", None)).exists():
            raise serializers.ValidationError("Bunday nomli rol mavjud.")
        return value


class PermissionInfoSerializer(serializers.Serializer):
    code = serializers.CharField()
    label = serializers.CharField()
    description = serializers.CharField()
    sensitive = serializers.BooleanField()
    locked_for = serializers.ListField(child=serializers.CharField(), help_text="Olib bo'lmaydigan rollar")


class PermissionGroupSerializer(serializers.Serializer):
    group = serializers.CharField()
    permissions = PermissionInfoSerializer(many=True)


class UserSerializer(serializers.ModelSerializer):
    role_name = serializers.SerializerMethodField()
    extra_permissions = PermissionListField(required=False, help_text="Rolidan tashqari berilgan ruxsatlar")
    denied_permissions = PermissionListField(required=False, help_text="Rolida bor, lekin olib qo'yilgan ruxsatlar")
    can_execute = serializers.SerializerMethodField(help_text="Topshiriq berish mumkin (ACCEPT_TASK)")
    direction_name = serializers.CharField(source="direction.name", read_only=True, default=None)
    mahalla_name = serializers.CharField(source="mahalla.name", read_only=True, default=None)
    organization_name = serializers.CharField(source="organization.name", read_only=True, default=None)
    active = serializers.BooleanField(source="is_active", required=False)
    blocked = serializers.BooleanField(
        source="is_blocked",
        required=False,
        help_text="true: kirish taqiqlangan. active=false va blocked=false: birinchi kirishda avtomatik faollashadi",
    )
    phone = PhoneField(required=False, allow_blank=True)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "full_name",
            "role",
            "role_name",
            "extra_permissions",
            "denied_permissions",
            "can_execute",
            "position",
            "direction",
            "direction_name",
            "mahalla",
            "mahalla_name",
            "organization",
            "organization_name",
            "telegram_id",
            "phone",
            "active",
            "blocked",
            "last_login",
            "date_joined",
        ]
        read_only_fields = ["id", "last_login", "date_joined"]

    def to_representation(self, instance):
        data = super().to_representation(instance)
        cabinet = self.context.get("cabinet_ids")
        if cabinet is not None and instance.direction_id not in cabinet and instance.pk != self.context["viewer_id"]:
            # Head of a shared mahalla/organization from another cabinet: the name is enough to assign a task.
            data.update(
                phone="",
                telegram_id=None,
                username="",
                direction=None,
                direction_name=None,
                last_login=None,
                date_joined=None,
                extra_permissions=[],
                denied_permissions=[],
            )
        return data

    def _roles(self) -> dict[str, AccessRole]:
        # One query per response, however many employees are listed.
        if not hasattr(self.root, "_access_roles"):
            self.root._access_roles = {role.code: role for role in AccessRole.objects.all()}
        return self.root._access_roles

    def get_role_name(self, obj) -> str:
        role = self._roles().get(obj.role)
        return role.name if role else obj.role

    def get_can_execute(self, obj) -> bool:
        role = self._roles().get(obj.role)
        return Perm.ACCEPT_TASK in combine(
            role.permissions if role else (), obj.extra_permissions, obj.denied_permissions
        )

    def validate_role(self, value):
        if not AccessRole.objects.filter(code=value).exists():
            raise serializers.ValidationError("Bunday rol mavjud emas.")
        return value

    def validate(self, attrs):
        def current(field, default=None):
            return attrs.get(field, getattr(self.instance, field, default))

        extra, denied = current("extra_permissions") or [], current("denied_permissions") or []
        if set(extra) & set(denied):
            raise serializers.ValidationError("Bitta ruxsatni bir vaqtda ham berib, ham olib bo'lmaydi.")
        role = current("role") or User._meta.get_field("role").default
        granted = combine(role_permission_map().get(role, ()), extra, denied)
        if Perm.VIEW_DIRECTION_TASKS in granted and Perm.VIEW_ALL_TASKS not in granted and current("direction") is None:
            raise serializers.ValidationError({"direction": "Bu rol uchun yo'nalish majburiy."})
        phone = attrs.get("phone")
        if phone and User.objects.filter(phone=phone).exclude(pk=getattr(self.instance, "pk", None)).exists():
            raise serializers.ValidationError({"phone": "Bu telefon raqami boshqa xodimga biriktirilgan."})
        return attrs

    @staticmethod
    def apply_access(user, attrs):
        """Move ``active``/``blocked`` from ``attrs`` onto the user."""
        active = attrs.pop("is_active", None)
        blocked = attrs.pop("is_blocked", None)
        if active is None and blocked is None:
            return
        if blocked is None:
            # Switching an active employee off blocks them; a waiting one keeps waiting.
            blocked = not active and (user.is_blocked or (user.is_active and not user._state.adding))
        user.set_access(active=user.is_active if active is None else active, blocked=blocked)

    def update(self, instance, validated_data):
        self.apply_access(instance, validated_data)
        return super().update(instance, validated_data)


class UserCreateSerializer(UserSerializer):
    username = serializers.RegexField(
        r"^[\w.@+-]+$", max_length=150, required=False, help_text="Bo'sh qoldirilsa avtomatik yaratiladi"
    )
    password = serializers.CharField(write_only=True, required=False, style={"input_type": "password"})

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("Bu login band.")
        return value

    class Meta(UserSerializer.Meta):
        fields = UserSerializer.Meta.fields + ["password"]

    def validate_password(self, value):
        password_validation.validate_password(value)
        return value

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        if not validated_data.get("username"):
            validated_data["username"] = f"u{uuid.uuid4().hex[:12]}"
        access = {key: validated_data.pop(key) for key in ("is_active", "is_blocked") if key in validated_data}
        user = User(**validated_data)
        self.apply_access(user, access)
        if password:
            user.set_password(password)
        else:
            # Telegram-only accounts have no web password until an admin sets one.
            user.set_unusable_password()
        user.save()
        return user


class UserBriefSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "full_name", "role", "position", "direction", "mahalla"]
        read_only_fields = fields


class MeSerializer(UserSerializer):
    permissions = serializers.SerializerMethodField()
    acting_for = serializers.SerializerMethodField()

    class Meta(UserSerializer.Meta):
        fields = UserSerializer.Meta.fields + ["permissions", "acting_for"]

    def get_permissions(self, obj) -> list[str]:
        return sorted(effective_permissions(obj))

    def get_acting_for(self, obj) -> list[dict]:
        delegations = Delegation.active().filter(substitute=obj).select_related("owner")
        return [
            {
                "delegation_id": str(item.id),
                "user_id": str(item.owner_id),
                "full_name": item.owner.full_name,
                "role": item.owner.role,
                "until": item.end.isoformat(),
            }
            for item in delegations
        ]


class MeUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["full_name"]


class SetPasswordSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_password(self, value):
        password_validation.validate_password(value, user=self.context.get("target_user"))
        return value


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True, style={"input_type": "password"})
    new_password = serializers.CharField(write_only=True, style={"input_type": "password"})

    def validate_old_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Joriy parol noto'g'ri.")
        return value

    def validate_new_password(self, value):
        password_validation.validate_password(value, user=self.context["request"].user)
        return value


class LoginSerializer(TokenObtainPairSerializer):
    """JWT login: returns access/refresh tokens and the current user profile."""

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        token["full_name"] = user.full_name
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = MeSerializer(self.user).data
        return data


class LoginResponseSerializer(serializers.Serializer):
    access = serializers.CharField()
    refresh = serializers.CharField()
    user = MeSerializer()


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class UserImportItemSerializer(UserCreateSerializer):
    pass


class UserImportSerializer(serializers.Serializer):
    employees = UserImportItemSerializer(many=True)


class DelegationSerializer(serializers.ModelSerializer):
    owner_name = serializers.CharField(source="owner.full_name", read_only=True)
    substitute_name = serializers.CharField(source="substitute.full_name", read_only=True)
    created_by_name = serializers.CharField(source="created_by.full_name", read_only=True, default=None)
    is_active = serializers.BooleanField(read_only=True)

    class Meta:
        model = Delegation
        fields = [
            "id",
            "owner",
            "owner_name",
            "substitute",
            "substitute_name",
            "start",
            "end",
            "reason",
            "created_by",
            "created_by_name",
            "created_at",
            "revoked_at",
            "is_active",
        ]
        read_only_fields = ["id", "created_by", "created_at", "revoked_at"]

    def validate(self, attrs):
        owner = attrs["owner"]
        substitute = attrs["substitute"]
        if owner == substitute or not owner.is_active or not substitute.is_active:
            raise serializers.ValidationError("Xodimlarni to'g'ri tanlang.")
        if attrs["end"] <= attrs["start"]:
            raise serializers.ValidationError({"end": "Tugash vaqti boshlanishdan keyin bo'lishi kerak."})
        if attrs["end"] <= timezone.now():
            raise serializers.ValidationError({"end": "Tugash vaqti o'tib ketgan."})
        if not attrs.get("reason", "").strip():
            raise serializers.ValidationError({"reason": "Sababni kiriting."})
        overlapping = Delegation.objects.filter(
            owner=owner,
            revoked_at__isnull=True,
            start__lt=attrs["end"],
            end__gt=attrs["start"],
        )
        if overlapping.exists():
            raise serializers.ValidationError("Ushbu davrda xodim uchun faol vakolat mavjud.")
        return attrs


class RegistrationRequestSerializer(serializers.ModelSerializer):
    phone = PhoneField()
    employee_name = serializers.CharField(source="employee.full_name", read_only=True, default=None)

    class Meta:
        model = RegistrationRequest
        fields = [
            "id",
            "telegram_id",
            "full_name",
            "phone",
            "status",
            "employee",
            "employee_name",
            "processed_at",
            "created_at",
        ]
        read_only_fields = ["id", "status", "employee", "processed_at", "created_at"]


class StaffAttachSerializer(serializers.Serializer):
    phone = PhoneField()
    role = serializers.CharField(required=False)
    position = serializers.CharField(max_length=255, required=False)


class RegistrationApproveSerializer(serializers.Serializer):
    # Inactive employees are allowed: new employees stay inactive until their Telegram request is approved.
    employee = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.all(),
        error_messages={"does_not_exist": "Xodim topilmadi. Sahifani yangilab, qayta urinib ko'ring."},
    )


class OtpRequestSerializer(serializers.Serializer):
    phone = PhoneField()


class OtpRequestResponseSerializer(serializers.Serializer):
    detail = serializers.CharField()
    phone = serializers.CharField(help_text="Niqoblangan raqam")
    expires_in = serializers.IntegerField(help_text="Kod amal qilish muddati (soniya)")
    resend_in = serializers.IntegerField(help_text="Qayta so'rashgacha kutish (soniya)")


class OtpVerifySerializer(serializers.Serializer):
    phone = PhoneField()
    code = serializers.RegexField(r"^\d{4,8}$", help_text="SMS orqali kelgan kod")


class TelegramLoginSerializer(serializers.Serializer):
    init_data = serializers.CharField(help_text="Telegram.WebApp.initData qatori (o'zgartirilmagan holda)")


class TelegramLinkSerializer(serializers.Serializer):
    telegram_id = serializers.RegexField(r"^\d{1,20}$")
    phone = PhoneField()
