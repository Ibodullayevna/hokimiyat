from decimal import Decimal

from rest_framework import serializers

from apps.organization.models import Direction, TelegramGroup
from apps.tasks.files import signed_url
from apps.tasks.models import TaskBatch

from . import progress
from .models import Intake, Portfolio, Protocol, ProtocolItem


class ProtocolItemSerializer(serializers.ModelSerializer):
    linked_by_label = serializers.CharField(source="get_linked_by_display", read_only=True)

    class Meta:
        model = ProtocolItem
        fields = ["text", "quantity", "unit", "confidence", "linked_by", "linked_by_label", "confirmed"]
        read_only_fields = fields


class ProtocolSerializer(serializers.ModelSerializer):
    """A protocol as seen from one task: only the bands about this task."""

    status_label = serializers.CharField(source="get_status_display", read_only=True)
    method_label = serializers.CharField(source="get_method_display", read_only=True)
    confirmed = serializers.SerializerMethodField()
    items = serializers.SerializerMethodField()
    files = serializers.SerializerMethodField()

    class Meta:
        model = Protocol
        fields = [
            "id",
            "number",
            "date",
            "unit_name",
            "summary",
            "recognized",
            "status",
            "status_label",
            "method_label",
            "note",
            "confirmed",
            "items",
            "files",
            "created_at",
        ]
        read_only_fields = fields

    def _own(self, obj) -> list[ProtocolItem]:
        return [item for item in obj.items.all() if item.task_id == self.context["task"].pk]

    def get_confirmed(self, obj) -> bool:
        return any(item.confirmed for item in self._own(obj))

    def get_items(self, obj) -> list[dict]:
        return ProtocolItemSerializer(self._own(obj), many=True).data

    def get_files(self, obj) -> list[dict]:
        request = self.context.get("request")
        return [
            {
                "name": item.source.name,
                "url": signed_url(request, "inbox" if item.inbox_document_id else "doc", item.source.pk),
            }
            for item in obj.files.all()
            if item.source
        ]


class PortfolioSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    url = serializers.SerializerMethodField()

    class Meta:
        model = Portfolio
        fields = ["status", "status_label", "version", "size", "pages", "built_at", "url"]
        read_only_fields = fields

    def get_url(self, obj) -> str | None:
        return signed_url(self.context.get("request"), "portfolio", obj.pk) if obj.file else None


class IntakeSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    sender_name = serializers.CharField(source="sender.full_name", read_only=True)

    class Meta:
        model = Intake
        fields = [
            "id",
            "sender_name",
            "caption",
            "status",
            "status_label",
            "confidence",
            "is_valid_evidence",
            "estimated_qty",
            "reason",
            "model",
            "created_at",
        ]
        read_only_fields = fields


class TaskMonitoringSerializer(serializers.Serializer):
    """Everything the monitoring knows about one task."""

    percent = serializers.SerializerMethodField()
    quantity_text = serializers.SerializerMethodField()
    protocol_problem = serializers.SerializerMethodField()
    can_confirm = serializers.SerializerMethodField()
    protocols = serializers.SerializerMethodField()
    intakes = serializers.SerializerMethodField()
    portfolio = serializers.SerializerMethodField()

    def get_percent(self, task) -> int:
        return progress.percent(task)

    def get_quantity_text(self, task) -> str:
        return progress.quantity_text(task)

    def get_protocol_problem(self, task) -> str:
        return progress.protocol_problem(task)

    def get_can_confirm(self, task) -> bool:
        return self.context["can_confirm"]

    def get_protocols(self, task) -> list[dict]:
        from .protocols import for_task

        return ProtocolSerializer(for_task(task), many=True, context={**self.context, "task": task}).data

    def get_intakes(self, task) -> list[dict]:
        return IntakeSerializer(task.intakes.select_related("sender")[:50], many=True).data

    def get_portfolio(self, task) -> dict | None:
        row = Portfolio.objects.select_related("task").filter(task=task).first()
        return PortfolioSerializer(row, context=self.context).data if row else None


class QuantitySerializer(serializers.Serializer):
    quantity = serializers.DecimalField(
        max_digits=12, decimal_places=2, min_value=Decimal(0), allow_null=True, help_text="null: tasdiqni bekor qilish"
    )


class MarkProtocolSerializer(serializers.Serializer):
    document = serializers.UUIDField(help_text="Topshiriq hujjati")


class ProtocolDecisionSerializer(serializers.Serializer):
    protocol = serializers.UUIDField()
    confirmed = serializers.BooleanField()


class RatingQuerySerializer(serializers.Serializer):
    batch = serializers.PrimaryKeyRelatedField(queryset=TaskBatch.objects.all(), required=False)
    direction = serializers.PrimaryKeyRelatedField(queryset=Direction.objects.all(), required=False)
    group = serializers.PrimaryKeyRelatedField(queryset=TelegramGroup.objects.all(), required=False)


class RatingRowSerializer(serializers.Serializer):
    place = serializers.IntegerField()
    unit_id = serializers.CharField()
    name = serializers.CharField()
    percent = serializers.IntegerField()
    tasks = serializers.IntegerField()
    completed_at = serializers.DateTimeField(allow_null=True)
    number = serializers.CharField()
    task_id = serializers.CharField()


class RatingSerializer(serializers.Serializer):
    rows = RatingRowSerializer(many=True)
    first = RatingRowSerializer(allow_null=True)
    not_started = serializers.IntegerField()
    average = serializers.IntegerField()


# ---------------------------------------------------------------------------
# Bot service
# ---------------------------------------------------------------------------
class RouteSerializer(serializers.Serializer):
    chat_id = serializers.CharField(max_length=64)
    telegram_id = serializers.CharField(max_length=64)
    has_hint = serializers.BooleanField(default=False, help_text="Javob xabari yoki izohda topshiriq raqami bor")


class GroupIntakeSerializer(serializers.Serializer):
    chat_id = serializers.CharField(max_length=64)
    message_id = serializers.IntegerField()
    sender_telegram_id = serializers.CharField(max_length=64)
    sender_name = serializers.CharField(max_length=255, allow_blank=True, default="")
    file = serializers.FileField()
    reply_to_message_id = serializers.IntegerField(required=False, allow_null=True)
    task_number = serializers.CharField(max_length=16, required=False, allow_blank=True, default="")
    media_group_id = serializers.CharField(required=False, allow_blank=True, default="", max_length=64)
    caption = serializers.CharField(required=False, allow_blank=True, default="")
    sent_at = serializers.DateTimeField(required=False)


class GroupConfirmSerializer(serializers.Serializer):
    chat_id = serializers.CharField(max_length=64)
    telegram_id = serializers.CharField(max_length=64)
    kind = serializers.ChoiceField(choices=["i", "p"], help_text="i: rasm va fayllar, p: bayonnoma")
    intake = serializers.IntegerField()
    task = serializers.IntegerField(min_value=0, help_text="Topshiriq tartib raqami, 0: hech biri")
