from rest_framework import serializers

from apps.organization.models import TelegramGroup
from apps.tasks.serializers import TaskCreateSerializer, TaskDocumentSerializer

from .models import Notification, TelegramGroupMember


class NotificationSerializer(serializers.ModelSerializer):
    task_number = serializers.CharField(source="task.number", read_only=True, default=None)
    task_title = serializers.CharField(source="task.title", read_only=True, default=None)
    is_read = serializers.SerializerMethodField()

    class Meta:
        model = Notification
        fields = [
            "id",
            "kind",
            "title",
            "body",
            "task",
            "task_number",
            "task_title",
            "created_at",
            "read_at",
            "is_read",
        ]
        read_only_fields = fields

    def get_is_read(self, obj) -> bool:
        return obj.read_at is not None


class UnreadCountSerializer(serializers.Serializer):
    unread = serializers.IntegerField()


# ---------------------------------------------------------------------------
# Bot (X-Bot-Secret) payloads
# ---------------------------------------------------------------------------
class GroupSyncSerializer(serializers.Serializer):
    chat_id = serializers.CharField(max_length=64)
    title = serializers.CharField(max_length=255, allow_blank=True, default="")
    event = serializers.ChoiceField(choices=[("joined", "joined"), ("left", "left"), ("updated", "updated")])


class BotGroupSerializer(serializers.ModelSerializer):
    direction_name = serializers.CharField(source="direction.name", read_only=True, default=None)

    class Meta:
        model = TelegramGroup
        fields = ["id", "name", "telegram_id", "status", "direction", "direction_name"]
        read_only_fields = fields


class GroupMemberSyncSerializer(serializers.Serializer):
    chat_id = serializers.CharField(max_length=64)
    telegram_id = serializers.CharField(max_length=64)
    full_name = serializers.CharField(max_length=255, allow_blank=True, default="")
    username = serializers.CharField(max_length=64, allow_blank=True, default="")
    active = serializers.BooleanField(default=True)


class GroupMemberSerializer(serializers.ModelSerializer):
    class Meta:
        model = TelegramGroupMember
        fields = ["id", "telegram_id", "full_name", "username", "is_active", "joined_at", "last_seen_at"]
        read_only_fields = fields


class GroupUploadSerializer(serializers.Serializer):
    chat_id = serializers.CharField(max_length=64)
    reply_to_message_id = serializers.IntegerField(required=False, allow_null=True)
    task_number = serializers.CharField(max_length=16, required=False, allow_blank=True, default="")
    sender_telegram_id = serializers.CharField(max_length=64)
    sender_name = serializers.CharField(max_length=255, allow_blank=True, default="")
    file = serializers.FileField()
    message_id = serializers.IntegerField(required=False, allow_null=True, default=None)
    media_group_id = serializers.CharField(required=False, allow_blank=True, default="", max_length=64)
    caption = serializers.CharField(required=False, allow_blank=True, default="")
    sent_at = serializers.DateTimeField(required=False)


class GroupUploadResultSerializer(serializers.Serializer):
    task_id = serializers.UUIDField()
    task_number = serializers.CharField()
    document = TaskDocumentSerializer()
    needs_submit = serializers.BooleanField(help_text="true — «Hisobotni yuborish» tugmasi ko'rsatiladi")
    auto_submit_minutes = serializers.IntegerField()


class GroupTextSerializer(serializers.Serializer):
    chat_id = serializers.CharField(max_length=64)
    message_id = serializers.IntegerField()
    reply_to_message_id = serializers.IntegerField(required=False, allow_null=True)
    task_number = serializers.CharField(max_length=16, required=False, allow_blank=True, default="")
    sender_telegram_id = serializers.CharField(max_length=64)
    sender_name = serializers.CharField(max_length=255, allow_blank=True, default="")
    text = serializers.CharField(max_length=4096)
    sent_at = serializers.DateTimeField(required=False)


class GroupChatSerializer(serializers.Serializer):
    chat_id = serializers.CharField(max_length=64)


class GroupLinkSerializer(serializers.Serializer):
    """Link stored messages to the task chosen with a button."""

    chat_id = serializers.CharField(max_length=64)
    message_id = serializers.IntegerField(help_text="Tugma chiqarilgan fayl xabari")
    telegram_id = serializers.CharField(max_length=64)
    task = serializers.UUIDField()


class GroupSubmitSerializer(serializers.Serializer):
    chat_id = serializers.CharField(max_length=64)
    telegram_id = serializers.CharField(max_length=64)
    full_name = serializers.CharField(max_length=255, allow_blank=True, default="")
    task = serializers.UUIDField()


class BotTaskSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    number = serializers.CharField()
    title = serializers.CharField()
    status = serializers.CharField()
    status_label = serializers.CharField(source="get_status_display")
    due_at = serializers.DateTimeField()
    is_overdue = serializers.BooleanField()
    review_mode = serializers.CharField()


class BotUserSerializer(serializers.Serializer):
    linked = serializers.BooleanField()
    full_name = serializers.CharField(allow_null=True)
    role = serializers.CharField(allow_null=True)
    can_create_task = serializers.BooleanField()
    unread_notifications = serializers.IntegerField()
    tasks = BotTaskSerializer(many=True)


class BotTaskCreateSerializer(TaskCreateSerializer):
    telegram_id = serializers.CharField(max_length=64)


class BotOptionExecutorSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField(source="full_name")
    position = serializers.CharField(allow_blank=True)


class BotOptionGroupSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()


class BotOptionDirectionSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    executors = BotOptionExecutorSerializer(many=True)
    groups = BotOptionGroupSerializer(many=True)


class BotRequirementSerializer(serializers.Serializer):
    value = serializers.CharField()
    label = serializers.CharField()


class BotTaskOptionsSerializer(serializers.Serializer):
    directions = BotOptionDirectionSerializer(many=True)
    requirements = BotRequirementSerializer(many=True)
