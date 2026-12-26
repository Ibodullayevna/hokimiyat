import django_filters
from django.db.models import Q
from rest_framework import viewsets

from apps.core.permissions import Perm, has_permission, require

from .models import AuditEntry
from .serializers import AuditEntrySerializer


class AuditFilter(django_filters.FilterSet):
    occurred_from = django_filters.IsoDateTimeFilter(field_name="occurred_at", lookup_expr="gte")
    occurred_to = django_filters.IsoDateTimeFilter(field_name="occurred_at", lookup_expr="lte")

    class Meta:
        model = AuditEntry
        fields = ["category", "actor", "task", "direction", "channel"]


class AuditEntryViewSet(viewsets.ReadOnlyModelViewSet):
    """Audit jurnali (faqat o'qish). Hammasini ko'rish huquqi bo'lmasa — faqat o'z yo'nalishi."""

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
        if not (has_permission(user, Perm.VIEW_ALL_TASKS) or has_permission(user, Perm.MANAGE_USERS)):
            own = Q(actor=user)
            if user.direction_id:
                own |= Q(direction_id=user.direction_id)
            qs = qs.filter(own)
        return qs
