from rest_framework import serializers

from apps.organization.models import Direction

from . import providers, service
from .models import AIReport, AISettings
from .pricing import price_for


class AISettingsSerializer(serializers.ModelSerializer):
    engine = serializers.SerializerMethodField(help_text="Hozir ishlatiladigan provayder va model")
    not_ready_reason = serializers.SerializerMethodField(help_text="Bo'sh bo'lsa AI ishlashga tayyor")
    providers = serializers.SerializerMethodField()

    class Meta:
        model = AISettings
        fields = [
            "enabled",
            "external_processing_allowed",
            "provider",
            "model",
            "review_model",
            "auto_approve",
            "auto_reject",
            "min_confidence",
            "monthly_budget_usd",
            "max_files",
            "auto_submit_minutes",
            "updated_at",
            "engine",
            "not_ready_reason",
            "providers",
        ]
        read_only_fields = ["updated_at"]

    def get_engine(self, obj) -> dict:
        engine = service.main_engine(obj)
        review = service.review_engine(obj)
        return {"provider": engine.provider, "model": engine.model, "review_model": review.model if review else ""}

    def get_not_ready_reason(self, obj) -> str:
        return service.not_ready_reason(obj)

    def get_providers(self, obj) -> list[dict]:
        """The key itself is never returned, only whether it is set."""
        return [
            {
                "code": info.code,
                "label": info.label,
                "key_env": info.key_env,
                "key_set": bool(providers.api_key(info.code)),
                "default_model": info.default_model,
                "models": info.models,
            }
            for info in providers.PROVIDERS.values()
        ]

    def validate_provider(self, value):
        if value and value not in providers.PROVIDERS:
            raise serializers.ValidationError("Bunday provayder yo'q.")
        return value

    def _check_model(self, value):
        if value and price_for(value) is None:
            raise serializers.ValidationError("Bu modelning narxi ko'rsatilmagan. Avval .env dagi AI_PRICES ga yozing.")
        return value

    validate_model = _check_model
    validate_review_model = _check_model

    def validate(self, attrs):
        provider = attrs.get("provider", self.instance.provider)
        model = attrs.get("model", self.instance.model)
        owner = providers.provider_of(model) if model else None
        if provider and owner and owner != provider:
            raise serializers.ValidationError({"model": "Model tanlangan provayderga tegishli emas."})
        return attrs


class AIReportSerializer(serializers.ModelSerializer):
    direction_name = serializers.CharField(source="direction.name", read_only=True, default=None)

    class Meta:
        model = AIReport
        fields = [
            "id",
            "kind",
            "direction",
            "direction_name",
            "start",
            "end",
            "facts",
            "narrative",
            "source",
            "note",
            "created_at",
        ]
        read_only_fields = fields


class ReportCreateSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=AIReport.Kind.choices)
    start = serializers.DateField(required=False)
    end = serializers.DateField(required=False)
    direction = serializers.PrimaryKeyRelatedField(queryset=Direction.objects.all(), required=False, allow_null=True)

    def validate(self, attrs):
        if attrs["kind"] == AIReport.Kind.CUSTOM:
            if not attrs.get("start") or not attrs.get("end"):
                raise serializers.ValidationError("Davr boshlanishi va tugashini kiriting.")
            if attrs["start"] > attrs["end"]:
                raise serializers.ValidationError({"end": "Tugash sanasi boshlanishdan keyin bo'lsin."})
            if (attrs["end"] - attrs["start"]).days > 366:
                raise serializers.ValidationError({"end": "Davr bir yildan oshmasin."})
        return attrs
