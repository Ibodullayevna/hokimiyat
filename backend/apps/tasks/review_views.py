"""Common orders, review queue, archive and statistics endpoints."""

import django_filters
from django.db.models import Count
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import Perm, require

from . import archive, review, services, stats
from .models import ArchiveRecord, Submission, Task, TaskBatch
from .serializers import (
    ArchiveDetailSerializer,
    ArchiveRecordSerializer,
    BatchCreateSerializer,
    ReviewDecideSerializer,
    ReviewItemSerializer,
    TaskBatchSerializer,
    TaskListSerializer,
)


@extend_schema_view(
    list=extend_schema(tags=["batches"], summary="Umumiy topshiriqlar"),
    retrieve=extend_schema(tags=["batches"], summary="Umumiy topshiriq"),
)
class TaskBatchViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Ko'p mahalla va tashkilotga yuborilgan topshiriqlar. Har biri uchun alohida ijro holati yuritiladi."""

    serializer_class = TaskBatchSerializer
    filterset_fields = ["direction"]
    search_fields = ["number", "title"]
    ordering_fields = ["created_at", "due_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return TaskBatch.objects.none()
        # Someone who sees one of the tasks (e.g. a mahalla head) must not learn how the others are doing.
        ids = services.supervised_tasks(self.request.user).exclude(batch=None).values("batch_id")
        return (
            TaskBatch.objects.filter(pk__in=ids)
            .select_related("creator", "direction")
            .annotate(**stats.counters("tasks__"))
            .order_by("-created_at")
        )

    @extend_schema(
        tags=["batches"],
        request=BatchCreateSerializer,
        responses={201: TaskBatchSerializer},
        summary="Topshiriqni ko'p mahalla va tashkilotga yuborish",
    )
    def create(self, request):
        serializer = BatchCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        batch = services.create_batch(request.user, serializer.validated_data)
        data = TaskBatchSerializer(self.get_queryset().get(pk=batch.pk)).data
        return Response(data, status=status.HTTP_201_CREATED)

    @extend_schema(tags=["batches"], responses=TaskListSerializer(many=True), summary="Har bir joy bo'yicha ijro")
    @action(detail=True, methods=["get"], pagination_class=None)
    def tasks(self, request, pk=None):
        rows = (
            services.supervised_tasks(request.user)
            .filter(batch=self.get_object())
            .select_related("executor", "creator", "direction", "mahalla", "organization", "group", "batch")
            .annotate(documents_count=Count("documents", distinct=True))
            .order_by("mahalla__name", "organization__name")
        )
        return Response(TaskListSerializer(rows, many=True).data)


class SubmissionFilter(django_filters.FilterSet):
    queue = django_filters.BooleanFilter(method="filter_queue", label="true — men hozir qaror bera oladiganlar")
    suspicious = django_filters.BooleanFilter(method="filter_suspicious")
    mahalla = django_filters.UUIDFilter(field_name="task__mahalla")
    organization = django_filters.UUIDFilter(field_name="task__organization")
    direction = django_filters.UUIDFilter(field_name="task__direction")
    date_from = django_filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    date_to = django_filters.DateFilter(field_name="created_at", lookup_expr="date__lte")

    class Meta:
        model = Submission
        fields = ["status", "task"]

    def filter_queue(self, queryset, name, value):
        return queryset.filter(pk__in=review.review_queue(self.request.user).values("pk")) if value else queryset

    def filter_suspicious(self, queryset, name, value):
        return queryset.filter(analyses__suspicious_files__gt=0).distinct() if value else queryset


@extend_schema_view(
    list=extend_schema(tags=["reviews"], summary="Hisobotlar va AI natijalari"),
    retrieve=extend_schema(tags=["reviews"], summary="Hisobot"),
)
class SubmissionViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = ReviewItemSerializer
    filterset_class = SubmissionFilter
    search_fields = ["task__number", "task__title", "submitted_by_name", "task__mahalla__name"]
    ordering_fields = ["created_at", "decided_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Submission.objects.none()
        return (
            review.visible_submissions(self.request.user)
            .select_related(
                "job",
                "task__executor",
                "task__creator",
                "task__direction",
                "task__mahalla",
                "task__organization",
                "task__group",
                "task__batch",
            )
            .prefetch_related("documents", "decisions", "analyses")
            .order_by("-created_at")
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        if self.request and self.request.user.is_authenticated:
            context["reviewable"] = set(review.review_queue(self.request.user).values_list("pk", flat=True))
        return context

    @extend_schema(
        tags=["reviews"],
        request=ReviewDecideSerializer,
        responses=ReviewItemSerializer,
        summary="Tekshiruvchi qarori: tasdiqlash yoki rad etish",
    )
    @action(detail=True, methods=["post"])
    def decide(self, request, pk=None):
        serializer = ReviewDecideSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        submission = self.get_object()
        review.decide(request.user, submission, **serializer.validated_data)
        return Response(self.get_serializer(self.get_queryset().get(pk=submission.pk)).data)


class ArchiveFilter(django_filters.FilterSet):
    mahalla = django_filters.UUIDFilter(field_name="task__mahalla")
    organization = django_filters.UUIDFilter(field_name="task__organization")
    executor = django_filters.UUIDFilter(field_name="task__executor")
    date_from = django_filters.DateFilter(field_name="approved_at", lookup_expr="date__gte")
    date_to = django_filters.DateFilter(field_name="approved_at", lookup_expr="date__lte")

    class Meta:
        model = ArchiveRecord
        fields = ["direction", "source"]


@extend_schema_view(
    list=extend_schema(tags=["archive"], summary="Tasdiqlangan topshiriqlar arxivi"),
    retrieve=extend_schema(tags=["archive"], summary="Arxiv yozuvi: fayllar, AI tahlili, tekshiruv tarixi"),
)
class ArchiveViewSet(viewsets.ReadOnlyModelViewSet):
    filterset_class = ArchiveFilter
    search_fields = ["task__number", "task__title", "task__mahalla__name", "task__executor__full_name"]
    ordering_fields = ["approved_at"]

    def get_serializer_class(self):
        return ArchiveRecordSerializer if self.action == "list" else ArchiveDetailSerializer

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return ArchiveRecord.objects.none()
        return archive.visible_archive(self.request.user).select_related(
            "direction", "task__mahalla", "task__organization", "task__executor"
        )


class StatsView(APIView):
    """Ijro statistikasi: umumiy, kabinet, mahalla, tashkilot, mas'ul bo'yicha va dinamika."""

    permission_classes = [permissions.IsAuthenticated, require(Perm.VIEW_ANALYTICS)]

    @extend_schema(
        tags=["dashboard"],
        summary="Hokim va kabinet statistikasi",
        responses={200: dict},
        parameters=[
            OpenApiParameter("date_from", str, description="Topshiriq berilgan sanadan"),
            OpenApiParameter("date_to", str, description="Topshiriq berilgan sanagacha"),
            OpenApiParameter("direction", str),
            OpenApiParameter("deputy", str),
            OpenApiParameter("organization", str),
            OpenApiParameter("mahalla", str),
            OpenApiParameter("executor", str),
            OpenApiParameter("status", str, description="Holat kodi yoki OVERDUE"),
            OpenApiParameter("interval", str, enum=list(stats.INTERVALS)),
        ],
    )
    def get(self, request):
        interval = request.query_params.get("interval", "day")
        if interval not in stats.INTERVALS:
            raise ValidationError({"interval": "day, week, month yoki year."})
        # Filter choices are limited to visible rows too, so ids of other cabinets simply match nothing.
        filterset = stats.StatsFilter(
            request.query_params, queryset=services.visible_tasks(request.user), request=request
        )
        if not filterset.is_valid():
            raise ValidationError(filterset.errors)
        tasks = Task.objects.filter(pk__in=filterset.qs.values("pk"))
        return Response(stats.overview(request.user, tasks, interval))
