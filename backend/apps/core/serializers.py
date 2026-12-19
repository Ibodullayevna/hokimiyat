from datetime import date

from rest_framework import serializers

from .models import PlatformSettings


class PlatformSettingsSerializer(serializers.ModelSerializer):
    working_days = serializers.ListField(child=serializers.IntegerField(min_value=1, max_value=7), allow_empty=False)
    holidays = serializers.ListField(child=serializers.DateField(), required=False)

    class Meta:
        model = PlatformSettings
        fields = [
            "working_days",
            "holidays",
            "file_limit_mb",
            "reminder_enabled",
            "morning_report",
            "reminder_time",
            "report_time",
            "updated_at",
        ]
        read_only_fields = ["updated_at"]

    def validate_working_days(self, value):
        return sorted(set(value))

    def validate_holidays(self, value: list[date]):
        return sorted({day.isoformat() for day in value})
