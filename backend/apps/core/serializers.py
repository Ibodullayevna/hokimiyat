from datetime import date

from rest_framework import serializers

from .models import Deployment, PlatformSettings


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
            "group_rating",
            "rating_time",
            "updated_at",
        ]
        read_only_fields = ["updated_at"]

    def validate_working_days(self, value):
        return sorted(set(value))

    def validate_holidays(self, value: list[date]):
        return sorted({day.isoformat() for day in value})


class DeploymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Deployment
        fields = ["id", "version", "commit", "built_at", "deployed_at"]
        read_only_fields = fields


class SystemCountsSerializer(serializers.Serializer):
    users = serializers.IntegerField()
    directions = serializers.IntegerField()
    tasks = serializers.IntegerField()
    documents = serializers.IntegerField()


class SystemInfoSerializer(serializers.Serializer):
    version = serializers.CharField()
    commit = serializers.CharField(allow_blank=True)
    built_at = serializers.DateTimeField(allow_null=True, help_text="Docker image yig'ilgan vaqt")
    deployed_at = serializers.DateTimeField(allow_null=True, help_text="Joriy versiya serverga yuklangan vaqt")
    started_at = serializers.DateTimeField(help_text="Server oxirgi marta ishga tushgan vaqt")
    uptime_seconds = serializers.IntegerField()
    server_time = serializers.DateTimeField()
    timezone = serializers.CharField()
    environment = serializers.CharField()
    python_version = serializers.CharField()
    django_version = serializers.CharField()
    database = serializers.CharField()
    database_version = serializers.CharField()
    counts = SystemCountsSerializer()
    deployments = DeploymentSerializer(many=True)
