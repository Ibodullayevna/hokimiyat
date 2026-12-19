from django.contrib.auth import password_validation
from django.utils import timezone
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from apps.core.permissions import Role, permissions_for

from .models import Delegation, RegistrationRequest, User


class UserSerializer(serializers.ModelSerializer):
    direction_name = serializers.CharField(source="direction.name", read_only=True, default=None)
    mahalla_name = serializers.CharField(source="mahalla.name", read_only=True, default=None)
    active = serializers.BooleanField(source="is_active", required=False)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "full_name",
            "role",
            "position",
            "direction",
            "direction_name",
            "mahalla",
            "mahalla_name",
            "telegram_id",
            "phone",
            "active",
            "last_login",
            "date_joined",
        ]
        read_only_fields = ["id", "last_login", "date_joined"]

    def validate(self, attrs):
        role = attrs.get("role", getattr(self.instance, "role", None))
        direction = attrs.get("direction", getattr(self.instance, "direction", None))
        if role == Role.DEPUTY and direction is None:
            raise serializers.ValidationError({"direction": "O'rinbosar uchun yo'nalish majburiy."})
        return attrs


class UserCreateSerializer(UserSerializer):
    password = serializers.CharField(write_only=True, required=False, style={"input_type": "password"})

    class Meta(UserSerializer.Meta):
        fields = UserSerializer.Meta.fields + ["password"]

    def validate_password(self, value):
        password_validation.validate_password(value)
        return value

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        user = User(**validated_data)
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
        return permissions_for(obj.role)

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
        fields = ["full_name", "phone"]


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


class RegistrationApproveSerializer(serializers.Serializer):
    employee = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(is_active=True))
