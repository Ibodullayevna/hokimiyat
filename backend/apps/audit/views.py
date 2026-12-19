import django_filters
from rest_framework import viewsets

from apps.core.permissions import Perm, Role, require

from .models import AuditEntry
from .serializers import AuditEntrySerializer


class AuditFilter(django_filters.FilterSet):
    occurred_from = django_filters.IsoDateTimeFilter(field_name="occurred_at", lookup_expr="gte")
    occurred_to = django_filters.IsoDateTimeFilter(field_name="occurred_at", lookup_expr="lte")

    class Meta:
        model = AuditEntry
        fields = ["category", "actor", "task", "direction", "channel"]


class AuditEntryViewSet(viewsets.ReadOnlyModelViewSet):
    """Audit jurnali (faqat o'qish). O'rinbosar faqat o'z yo'nalishini ko'radi."""

    serializer_class = AuditEntrySerializer
    permission_classes = [require(Perm.VIEW_AUDIT)]
    filterset_class = AuditFilter
    search_fields = ["actor_name", "action", "description", "reference"]
    ordering_fields = ["occurred_at", "category"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return AuditEntry.objects.none()
        qs = AuditEntry.objects.select_related("task")
        user = self.request.user
        if user.role == Role.DEPUTY:
            qs = qs.filter(direction_id=user.direction_id)
        return qs
