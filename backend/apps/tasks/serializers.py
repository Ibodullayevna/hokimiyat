from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.models import User
from apps.organization.models import Direction, Mahalla, TelegramGroup

from .models import (
    DocumentRequirement,
    ExtensionRequest,
    InboxDocument,
    Signature,
    Task,
    TaskComment,
    TaskDelay,
    TaskDocument,
    TimelineEvent,
)


class TaskDocumentSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    original_url = serializers.SerializerMethodField()
    viewed_by = serializers.PrimaryKeyRelatedField(many=True, read_only=True)
    is_current = serializers.SerializerMethodField()

    class Meta:
        model = TaskDocument
        fields = [
            "id",
            "name",
            "mime_type",
            "size",
            "version",
            "uploaded_by",
            "uploaded_by_name",
            "uploaded_at",
            "channel",
            "checksum",
            "scan_status",
            "live_photo",
            "captured_at",
            "capture_location",
            "url",
            "original_url",
            "viewed_by",
            "is_current",
        ]
        read_only_fields = fields

    def _absolute(self, field) -> str | None:
        if not field:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(field.url) if request else field.url

    def get_url(self, obj) -> str | None:
        return self._absolute(obj.file)

    def get_original_url(self, obj) -> str | None:
        return self._absolute(obj.original_file)

    def get_is_current(self, obj) -> bool:
        current_ids = self.context.get("current_document_ids")
        if current_ids is None:
            return True
        return obj.pk in current_ids


class SignatureSerializer(serializers.ModelSerializer):
    on_behalf_of_name = serializers.CharField(source="on_behalf_of.full_name", read_only=True, default=None)

    class Meta:
        model = Signature
        fields = [
            "id",
            "signer",
            "signer_name",
            "on_behalf_of",
            "on_behalf_of_name",
            "stage",
            "round",
            "document_hashes",
            "signed_at",
        ]
        read_only_fields = fields


class TimelineEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = TimelineEvent
        fields = ["id", "actor", "actor_name", "action", "from_status", "to_status", "reason", "occurred_at"]
        read_only_fields = fields


class TaskCommentSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaskComment
        fields = ["id", "author", "author_name", "text", "created_at"]
        read_only_fields = ["id", "author", "author_name", "created_at"]


class TaskDelaySerializer(serializers.ModelSerializer):
    class Meta:
        model = TaskDelay
        fields = ["id", "stage", "responsible", "responsible_name", "minutes", "recorded_at"]
        read_only_fields = fields


class TaskListSerializer(serializers.ModelSerializer):
    executor_name = serializers.CharField(source="executor.full_name", read_only=True)
    creator_name = serializers.CharField(source="creator.full_name", read_only=True)
    direction_name = serializers.CharField(source="direction.name", read_only=True)
    mahalla_name = serializers.CharField(source="mahalla.name", read_only=True, default=None)
    group_name = serializers.CharField(source="group.name", read_only=True, default=None)
    is_overdue = serializers.BooleanField(read_only=True)
    documents_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Task
        fields = [
            "id",
            "number",
            "title",
            "status",
            "requirement",
            "creator",
            "creator_name",
            "executor",
            "executor_name",
            "direction",
            "direction_name",
            "mahalla",
            "mahalla_name",
            "group",
            "group_name",
            "approval_round",
            "created_at",
            "due_at",
            "original_due_at",
            "stage_due_at",
            "completed_at",
            "is_mayor_task",
            "is_extended",
            "has_document_problem",
            "is_overdue",
            "documents_count",
        ]
        read_only_fields = fields


class TaskDetailSerializer(TaskListSerializer):
    documents = serializers.SerializerMethodField()
    signatures = SignatureSerializer(many=True, read_only=True)
    current_signatures = serializers.SerializerMethodField()
    timeline = TimelineEventSerializer(many=True, read_only=True)
    comments = TaskCommentSerializer(many=True, read_only=True)
    delays = TaskDelaySerializer(many=True, read_only=True)

    class Meta(TaskListSerializer.Meta):
        fields = TaskListSerializer.Meta.fields + [
            "description",
            "report_text",
            "return_reason",
            "cancellation_reason",
            "documents",
            "signatures",
            "current_signatures",
            "timeline",
            "comments",
            "delays",
            "updated_at",
        ]
        read_only_fields = fields

    @extend_schema_field(TaskDocumentSerializer(many=True))
    def get_documents(self, obj):
        current_ids = {d.pk for d in obj.current_documents()}
        context = {**self.context, "current_document_ids": current_ids}
        return TaskDocumentSerializer(obj.documents.all(), many=True, context=context).data

    @extend_schema_field(SignatureSerializer(many=True))
    def get_current_signatures(self, obj):
        return SignatureSerializer(obj.current_signatures(), many=True).data


class TaskCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=500)
    description = serializers.CharField()
    direction = serializers.PrimaryKeyRelatedField(queryset=Direction.objects.all())
    executor = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(is_active=True))
    group = serializers.PrimaryKeyRelatedField(queryset=TelegramGroup.objects.all(), required=False, allow_null=True)
    mahalla = serializers.PrimaryKeyRelatedField(queryset=Mahalla.objects.all(), required=False, allow_null=True)
    due_at = serializers.DateTimeField()
    requirement = serializers.ChoiceField(choices=DocumentRequirement.choices)

    def validate_title(self, value):
        if not value.strip():
            raise serializers.ValidationError("Sarlavhani kiriting.")
        return value

    def validate_description(self, value):
        if not value.strip():
            raise serializers.ValidationError("Tavsifni kiriting.")
        return value


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(allow_blank=False, trim_whitespace=True)


class OptionalReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default="")


class SubmitReportSerializer(serializers.Serializer):
    report_text = serializers.CharField(required=False, allow_blank=True, default="")


class CommentCreateSerializer(serializers.Serializer):
    text = serializers.CharField()


class ChangeDeadlineSerializer(OptionalReasonSerializer):
    due_at = serializers.DateTimeField()


class BulkSignSerializer(serializers.Serializer):
    task_ids = serializers.ListField(child=serializers.UUIDField(), allow_empty=False, max_length=200)


class DocumentUploadSerializer(serializers.Serializer):
    file = serializers.FileField()
    original_file = serializers.FileField(required=False, help_text="Suv belgisisiz asl surat (jonli kamera uchun)")
    channel = serializers.ChoiceField(choices=[("WEB", "WEB"), ("TABLET", "TABLET")], default="WEB")
    live_photo = serializers.BooleanField(default=False)
    captured_at = serializers.DateTimeField(required=False, allow_null=True)
    capture_location = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        if attrs.get("live_photo"):
            captured_at = attrs.get("captured_at")
            if not captured_at:
                raise serializers.ValidationError({"captured_at": "Jonli surat vaqti majburiy."})
            if abs((timezone.now() - captured_at).total_seconds()) > 15 * 60:
                raise serializers.ValidationError(
                    {"captured_at": "Jonli surat 15 daqiqa ichida olingan bo'lishi kerak."}
                )
        return attrs


class ExtensionRequestSerializer(serializers.ModelSerializer):
    task_number = serializers.CharField(source="task.number", read_only=True)
    task_title = serializers.CharField(source="task.title", read_only=True)

    class Meta:
        model = ExtensionRequest
        fields = [
            "id",
            "task",
            "task_number",
            "task_title",
            "requested_by",
            "requested_by_name",
            "original_due_at",
            "requested_due_at",
            "reason",
            "status",
            "deputy",
            "deputy_name",
            "deputy_opinion",
            "deputy_at",
            "decision_by",
            "decision_by_name",
            "decision_reason",
            "decision_at",
            "created_at",
        ]
        read_only_fields = fields


class ExtensionCreateSerializer(serializers.Serializer):
    task = serializers.PrimaryKeyRelatedField(queryset=Task.objects.all())
    requested_due_at = serializers.DateTimeField()
    reason = serializers.CharField()


class ExtensionOpinionSerializer(serializers.Serializer):
    opinion = serializers.CharField()


class ExtensionDecisionSerializer(serializers.Serializer):
    approved = serializers.BooleanField()
    reason = serializers.CharField()


class InboxDocumentSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    group_name = serializers.CharField(source="group.name", read_only=True, default=None)
    direction_name = serializers.CharField(source="direction.name", read_only=True)

    class Meta:
        model = InboxDocument
        fields = [
            "id",
            "name",
            "mime_type",
            "size",
            "checksum",
            "sender_name",
            "sender_telegram_id",
            "group",
            "group_name",
            "direction",
            "direction_name",
            "received_at",
            "attached_task",
            "attached_at",
            "url",
        ]
        read_only_fields = fields

    def get_url(self, obj) -> str | None:
        if not obj.file:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(obj.file.url) if request else obj.file.url


class InboxReceiveSerializer(serializers.Serializer):
    file = serializers.FileField()
    sender_name = serializers.CharField()
    sender_telegram_id = serializers.CharField(required=False, allow_blank=True, default="")
    group_telegram_id = serializers.CharField(required=False, allow_blank=True, default="")
    direction = serializers.PrimaryKeyRelatedField(queryset=Direction.objects.all(), required=False)

    def validate(self, attrs):
        group = None
        if attrs.get("group_telegram_id"):
            group = TelegramGroup.objects.filter(telegram_id=attrs["group_telegram_id"]).first()
        direction = attrs.get("direction") or (group.direction if group else None)
        if direction is None:
            raise serializers.ValidationError("Yo'nalish yoki unga bog'langan guruh ko'rsatilishi kerak.")
        attrs["group"] = group
        attrs["direction"] = direction
        return attrs


class InboxAttachSerializer(serializers.Serializer):
    task = serializers.PrimaryKeyRelatedField(queryset=Task.objects.all())
