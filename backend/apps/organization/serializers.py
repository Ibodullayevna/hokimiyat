import uuid

from django.utils.text import slugify
from rest_framework import serializers
from rest_framework.validators import UniqueValidator

from apps.core.permissions import Perm, has_permission

from .models import Direction, Mahalla, Organization, TelegramGroup


def _own_directions_only(data: dict, context: dict) -> dict:
    """Do not tell one cabinet which other cabinets work with the same mahalla or organization."""
    visible = context.get("direction_ids")
    if visible is not None:
        data["directions"] = [pk for pk in data["directions"] if str(pk) in visible]
    return data


class DirectionSerializer(serializers.ModelSerializer):
    code = serializers.SlugField(
        max_length=50,
        required=False,
        validators=[UniqueValidator(Direction.objects.all(), message="Bu kod band.")],
        help_text="Bo'sh qoldirilsa nomidan yaratiladi",
    )
    deputy_name = serializers.CharField(source="deputy.full_name", read_only=True, default=None)
    employees_count = serializers.SerializerMethodField()
    groups_count = serializers.SerializerMethodField()
    tasks_count = serializers.SerializerMethodField()

    class Meta:
        model = Direction
        fields = [
            "id",
            "code",
            "name",
            "deputy",
            "deputy_name",
            "employees_count",
            "groups_count",
            "tasks_count",
            "archive_group",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_employees_count(self, obj) -> int:
        return obj.employees.count()

    def get_groups_count(self, obj) -> int:
        return obj.groups.count()

    def get_tasks_count(self, obj) -> int:
        return obj.tasks.count()

    def validate(self, attrs):
        group = attrs.get("archive_group")
        if group is not None and group.direction_id != getattr(self.instance, "pk", None):
            raise serializers.ValidationError({"archive_group": "Arxiv guruhi shu yo'nalishga biriktirilgan bo'lsin."})
        return attrs

    def validate_name(self, value):
        if Direction.objects.filter(name__iexact=value).exclude(pk=getattr(self.instance, "pk", None)).exists():
            raise serializers.ValidationError("Bunday nomli yo'nalish mavjud.")
        return value

    def validate_deputy(self, value):
        if value is None or value.pk == getattr(self.instance, "deputy_id", None):
            return value
        if value.is_blocked:
            raise serializers.ValidationError("Bloklangan xodimni rahbar qilib bo'lmaydi.")
        if not has_permission(value, Perm.FIRST_SIGN):
            raise serializers.ValidationError("Bu xodimda birinchi imzo ruxsati yo'q. Avval roliga ruxsat bering.")
        elsewhere = value.direction_id and value.direction_id != getattr(self.instance, "pk", None)
        if elsewhere and not has_permission(value, Perm.VIEW_ALL_TASKS):
            raise serializers.ValidationError(
                "Bu xodim boshqa yo'nalishga biriktirilgan. Avval yo'nalishini o'zgartiring."
            )
        return value

    def create(self, validated_data):
        if not validated_data.get("code"):
            code = slugify(validated_data["name"])[:40]
            if not code or Direction.objects.filter(code=code).exists():
                code = f"{code or 'direction'}-{uuid.uuid4().hex[:6]}"
            validated_data["code"] = code
        return super().create(validated_data)


class MahallaSerializer(serializers.ModelSerializer):
    manager_name = serializers.CharField(source="manager.full_name", read_only=True, default=None)

    class Meta:
        model = Mahalla
        fields = ["id", "name", "active", "manager", "manager_name", "directions", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def to_representation(self, instance):
        return _own_directions_only(super().to_representation(instance), self.context)


class OrganizationSerializer(serializers.ModelSerializer):
    head_name = serializers.CharField(source="head.full_name", read_only=True, default=None)

    class Meta:
        model = Organization
        fields = ["id", "name", "kind", "active", "head", "head_name", "directions", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def to_representation(self, instance):
        return _own_directions_only(super().to_representation(instance), self.context)


class UnitNameSerializer(serializers.Serializer):
    """Only the name: which cabinet works with the unit is not disclosed."""

    id = serializers.UUIDField()
    name = serializers.CharField()


class GroupClaimSerializer(serializers.Serializer):
    telegram_id = serializers.CharField(max_length=64, help_text="Guruhda /id buyrug'i ko'rsatgan raqam")
    mahalla = serializers.PrimaryKeyRelatedField(queryset=Mahalla.objects.all(), required=False, allow_null=True)
    organization = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.all(), required=False, allow_null=True
    )
    monitoring = serializers.BooleanField(required=False)


class ArchiveGroupSerializer(serializers.Serializer):
    group = serializers.PrimaryKeyRelatedField(queryset=TelegramGroup.objects.all(), allow_null=True)


class TelegramGroupSerializer(serializers.ModelSerializer):
    direction_name = serializers.CharField(source="direction.name", read_only=True, default=None)
    mahalla_name = serializers.CharField(source="mahalla.name", read_only=True, default=None)
    organization_name = serializers.CharField(source="organization.name", read_only=True, default=None)
    members_count = serializers.SerializerMethodField()

    class Meta:
        model = TelegramGroup
        fields = [
            "id",
            "name",
            "telegram_id",
            "direction",
            "direction_name",
            "mahalla",
            "mahalla_name",
            "organization",
            "organization_name",
            "status",
            "monitoring",
            "members_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "members_count", "created_at", "updated_at"]

    def get_members_count(self, obj) -> int:
        return obj.members.filter(is_active=True).count()
