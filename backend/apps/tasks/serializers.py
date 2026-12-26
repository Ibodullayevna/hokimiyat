from decimal import Decimal

from django.utils import timezone
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.models import User
from apps.core.permissions import Perm, has_permission
from apps.organization.models import Direction, Mahalla, Organization, TelegramGroup

from .files import signed_url
from .models import (
    ArchiveRecord,
    DocumentRequirement,
    ExtensionRequest,
    InboxDocument,
    ReviewDecision,
    ReviewMode,
    Signature,
    Submission,
    Task,
    TaskBatch,
    TaskComment,
    TaskCriterion,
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

    def get_url(self, obj) -> str | None:
        return signed_url(self.context.get("request"), "doc", obj.pk) if obj.file else None

    def get_original_url(self, obj) -> str | None:
        return signed_url(self.context.get("request"), "doc-original", obj.pk) if obj.original_file else None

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
    organization_name = serializers.CharField(source="organization.name", read_only=True, default=None)
    batch_number = serializers.CharField(source="batch.number", read_only=True, default=None)
    progress_percent = serializers.SerializerMethodField()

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
            "organization",
            "organization_name",
            "batch",
            "batch_number",
            "review_mode",
            "is_confidential",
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
            "requires_protocol",
            "has_protocol",
            "target_qty",
            "unit",
            "estimated_qty",
            "protocol_qty",
            "confirmed_qty",
            "progress_percent",
        ]
        read_only_fields = fields

    def get_progress_percent(self, obj) -> int:
        from apps.monitoring.progress import percent

        return percent(obj)


class CriterionSerializer(serializers.ModelSerializer):
    text = serializers.CharField(max_length=500)
    min_files = serializers.IntegerField(min_value=1, max_value=20, default=1)

    class Meta:
        model = TaskCriterion
        fields = ["position", "text", "evidence", "min_files"]
        read_only_fields = ["position"]


class ReviewDecisionSerializer(serializers.ModelSerializer):
    class Meta:
        model = ReviewDecision
        fields = ["id", "source", "decision", "reviewer", "reviewer_name", "comment", "created_at"]
        read_only_fields = fields


class SubmissionSerializer(serializers.ModelSerializer):
    documents = serializers.PrimaryKeyRelatedField(many=True, read_only=True)
    decisions = ReviewDecisionSerializer(many=True, read_only=True)
    analysis = serializers.SerializerMethodField(help_text="Oxirgi muvaffaqiyatli tahlil")
    waiting_note = serializers.SerializerMethodField(help_text="AI navbatida kutish sababi")

    class Meta:
        model = Submission
        fields = [
            "id",
            "number",
            "text",
            "status",
            "reason",
            "submitted_by",
            "submitted_by_name",
            "channel",
            "created_at",
            "decided_at",
            "documents",
            "decisions",
            "analysis",
            "waiting_note",
        ]
        read_only_fields = fields

    @extend_schema_field(dict)
    def get_analysis(self, obj):
        analysis = next((item for item in obj.analyses.all() if item.status == "SUCCESS"), None)
        if analysis is None:
            return None
        return {
            "id": str(analysis.pk),
            "provider": analysis.provider,
            "model": analysis.model,
            "decision": analysis.decision,
            "confidence": analysis.confidence,
            "summary": analysis.summary,
            "reason": analysis.reason,
            "criteria": analysis.criteria,
            "files": [self._file(item) for item in analysis.files],
            "created_at": analysis.created_at,
        }

    def _file(self, item: dict) -> dict:
        """The other task behind a duplicate is named only to people who may see all tasks."""
        request = self.context.get("request")
        if request and has_permission(request.user, Perm.VIEW_ALL_TASKS):
            return item
        hidden = {"other_task", "other_number"}
        flags = [{key: value for key, value in flag.items() if key not in hidden} for flag in item.get("flags", [])]
        return {**item, "flags": flags}

    def get_waiting_note(self, obj) -> str:
        job = getattr(obj, "job", None)
        return job.note if job and job.status == "WAITING" and obj.status == "QUEUED" else ""


class ReviewItemSerializer(SubmissionSerializer):
    """A report with the task it belongs to, for the review queue and the AI results page."""

    task = TaskListSerializer(read_only=True)
    can_review = serializers.SerializerMethodField()

    class Meta(SubmissionSerializer.Meta):
        fields = [*SubmissionSerializer.Meta.fields, "task", "can_review"]
        read_only_fields = fields

    def get_can_review(self, obj) -> bool:
        return obj.pk in self.context.get("reviewable", ())


class ReviewDecideSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=[("APPROVED", "Tasdiqlash"), ("REJECTED", "Rad etish")])
    comment = serializers.CharField(required=False, allow_blank=True, default="", max_length=2000)


class TaskDetailSerializer(TaskListSerializer):
    criteria = CriterionSerializer(many=True, read_only=True)
    submissions = SubmissionSerializer(many=True, read_only=True)
    telegram_messages = serializers.SerializerMethodField()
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
            "criteria",
            "submissions",
            "telegram_messages",
            "updated_at",
        ]
        read_only_fields = fields

    @extend_schema_field(serializers.ListField(child=serializers.DictField()))
    def get_telegram_messages(self, obj):
        return [
            {
                "chat_id": item.chat_id,
                "message_id": item.message_id,
                "user_id": item.telegram_user_id,
                "sender_name": item.sender_name,
                "kind": item.kind,
                "document": str(item.document_id) if item.document_id else None,
                "sent_at": item.sent_at,
            }
            for item in obj.telegram_messages.all()
        ]

    @extend_schema_field(TaskDocumentSerializer(many=True))
    def get_documents(self, obj):
        current_ids = {d.pk for d in obj.current_documents()}
        context = {**self.context, "current_document_ids": current_ids}
        return TaskDocumentSerializer(obj.documents.all(), many=True, context=context).data

    @extend_schema_field(SignatureSerializer(many=True))
    def get_current_signatures(self, obj):
        return SignatureSerializer(obj.current_signatures(), many=True).data


class TaskCommonSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=500)
    description = serializers.CharField()
    direction = serializers.PrimaryKeyRelatedField(queryset=Direction.objects.all())
    group = serializers.PrimaryKeyRelatedField(queryset=TelegramGroup.objects.all(), required=False, allow_null=True)
    due_at = serializers.DateTimeField()
    requirement = serializers.ChoiceField(choices=DocumentRequirement.choices)
    review_mode = serializers.ChoiceField(
        choices=ReviewMode.choices, required=False, help_text="Berilmasa: AI yoqilgan bo'lsa AI, aks holda imzo"
    )
    is_confidential = serializers.BooleanField(default=False)
    criteria = CriterionSerializer(many=True, required=False, max_length=20)
    requires_protocol = serializers.BooleanField(default=False, help_text="Bayonnomasiz 100% yopilmaydi")
    target_qty = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal("0.01"), required=False, allow_null=True
    )
    unit = serializers.CharField(max_length=32, required=False, allow_blank=True)

    def validate_title(self, value):
        if not value.strip():
            raise serializers.ValidationError("Sarlavhani kiriting.")
        return value

    def validate_description(self, value):
        if not value.strip():
            raise serializers.ValidationError("Tavsifni kiriting.")
        return value


class TaskCreateSerializer(TaskCommonSerializer):
    executor = serializers.PrimaryKeyRelatedField(queryset=User.objects.filter(is_active=True))
    mahalla = serializers.PrimaryKeyRelatedField(queryset=Mahalla.objects.all(), required=False, allow_null=True)
    organization = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.all(), required=False, allow_null=True
    )


class BatchCreateSerializer(TaskCommonSerializer):
    mahallas = serializers.PrimaryKeyRelatedField(
        queryset=Mahalla.objects.filter(active=True).select_related("manager"), many=True, required=False
    )
    organizations = serializers.PrimaryKeyRelatedField(
        queryset=Organization.objects.filter(active=True).select_related("head"), many=True, required=False
    )


class TaskBatchSerializer(serializers.ModelSerializer):
    creator_name = serializers.CharField(source="creator.full_name", read_only=True)
    direction_name = serializers.CharField(source="direction.name", read_only=True)
    total = serializers.IntegerField(read_only=True)
    completed = serializers.IntegerField(read_only=True)
    in_review = serializers.IntegerField(read_only=True)
    rejected = serializers.IntegerField(read_only=True)
    overdue = serializers.IntegerField(read_only=True)
    percent = serializers.SerializerMethodField()

    class Meta:
        model = TaskBatch
        fields = [
            "id",
            "number",
            "title",
            "description",
            "creator_name",
            "direction",
            "direction_name",
            "due_at",
            "created_at",
            "total",
            "completed",
            "in_review",
            "rejected",
            "overdue",
            "percent",
        ]
        read_only_fields = fields

    def get_percent(self, obj) -> float:
        return round(obj.completed * 100 / obj.total, 1) if obj.total else 0.0


class ArchiveRecordSerializer(serializers.ModelSerializer):
    number = serializers.CharField(source="task.number", read_only=True)
    title = serializers.CharField(source="task.title", read_only=True)
    direction_name = serializers.CharField(source="direction.name", read_only=True)
    mahalla_name = serializers.CharField(source="task.mahalla.name", read_only=True, default=None)
    organization_name = serializers.CharField(source="task.organization.name", read_only=True, default=None)
    executor_name = serializers.CharField(source="task.executor.full_name", read_only=True)

    class Meta:
        model = ArchiveRecord
        fields = [
            "id",
            "task",
            "number",
            "title",
            "direction",
            "direction_name",
            "mahalla_name",
            "organization_name",
            "executor_name",
            "approved_by_name",
            "source",
            "approved_at",
            "summary",
        ]
        read_only_fields = fields


class ArchiveDetailSerializer(ArchiveRecordSerializer):
    snapshot = serializers.SerializerMethodField()

    class Meta(ArchiveRecordSerializer.Meta):
        fields = [*ArchiveRecordSerializer.Meta.fields, "snapshot"]
        read_only_fields = fields

    @extend_schema_field(dict)
    def get_snapshot(self, obj):
        snapshot = dict(obj.snapshot)
        request = self.context.get("request")
        snapshot["files"] = [
            {**item, "url": signed_url(request, "doc", item["id"])} for item in snapshot.get("files", [])
        ]
        if snapshot.get("ai"):
            cleaner = SubmissionSerializer(context=self.context)
            snapshot["ai"] = {
                **snapshot["ai"],
                "files": [cleaner._file(item) for item in snapshot["ai"].get("files", [])],
            }
        return snapshot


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
    channel = serializers.ChoiceField(
        choices=[("WEB", "WEB"), ("TABLET", "TABLET"), ("TELEGRAM", "TELEGRAM")], default="WEB"
    )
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
        return signed_url(self.context.get("request"), "inbox", obj.pk) if obj.file else None


class InboxReceiveSerializer(serializers.Serializer):
    file = serializers.FileField()
    sender_name = serializers.CharField()
    sender_telegram_id = serializers.CharField(required=False, allow_blank=True, default="")
    group_telegram_id = serializers.CharField(required=False, allow_blank=True, default="")
    message_id = serializers.IntegerField(required=False, allow_null=True, default=None)
    media_group_id = serializers.CharField(required=False, allow_blank=True, default="", max_length=64)
    caption = serializers.CharField(required=False, allow_blank=True, default="")
    sent_at = serializers.DateTimeField(required=False)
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
