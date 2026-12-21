from rest_framework import serializers

from .models import Direction, Mahalla, TelegramGroup


class DirectionSerializer(serializers.ModelSerializer):
    deputy_name = serializers.CharField(source="deputy.full_name", read_only=True, default=None)

    class Meta:
        model = Direction
        fields = ["id", "code", "name", "deputy", "deputy_name", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class MahallaSerializer(serializers.ModelSerializer):
    manager_name = serializers.CharField(source="manager.full_name", read_only=True, default=None)

    class Meta:
        model = Mahalla
        fields = ["id", "name", "active", "manager", "manager_name", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]


class TelegramGroupSerializer(serializers.ModelSerializer):
    direction_name = serializers.CharField(source="direction.name", read_only=True, default=None)
    mahalla_name = serializers.CharField(source="mahalla.name", read_only=True, default=None)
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
            "status",
            "members_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "members_count", "created_at", "updated_at"]

    def get_members_count(self, obj) -> int:
        return obj.members.filter(is_active=True).count()
