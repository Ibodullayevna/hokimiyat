from rest_framework import serializers

from .models import AuditEntry


class AuditEntrySerializer(serializers.ModelSerializer):
    task_number = serializers.CharField(source="task.number", read_only=True, default=None)

    class Meta:
        model = AuditEntry
        fields = [
            "id",
            "actor",
            "actor_name",
            "action",
            "category",
            "description",
            "reference",
            "channel",
            "task",
            "task_number",
            "direction",
            "from_status",
            "to_status",
            "occurred_at",
        ]
        read_only_fields = fields
