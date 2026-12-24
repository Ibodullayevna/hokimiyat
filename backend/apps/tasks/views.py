import django_filters
from django.db.models import Count, F, Prefetch, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bot.messages import log_message, seen
from apps.core.permissions import IsTelegramBot, Perm, has_permission

from . import services
from .models import (
    CLOSED_STATUSES,
    EXECUTION_STATUSES,
    REVIEW_STATUSES,
    ExtensionRequest,
    ExtensionStatus,
    InboxDocument,
    Signature,
    Submission,
    Task,
    TaskStatus,
)
from .serializers import (
    BulkSignSerializer,
    ChangeDeadlineSerializer,
    CommentCreateSerializer,
    DocumentUploadSerializer,
    ExtensionCreateSerializer,
    ExtensionDecisionSerializer,
    ExtensionOpinionSerializer,
    ExtensionRequestSerializer,
    InboxAttachSerializer,
    InboxDocumentSerializer,
    InboxReceiveSerializer,
    ReasonSerializer,
    SubmitReportSerializer,
    TaskCommentSerializer,
    TaskCreateSerializer,
    TaskDetailSerializer,
    TaskDocumentSerializer,
    TaskListSerializer,
)


class TaskFilter(django_filters.FilterSet):
    status = django_filters.MultipleChoiceFilter(choices=TaskStatus.choices)
    overdue = django_filters.BooleanFilter(method="filter_overdue")
    awaiting_me = django_filters.BooleanFilter(method="filter_awaiting_me", label="Mening navbatimdagi topshiriqlar")
    due_from = django_filters.IsoDateTimeFilter(field_name="due_at", lookup_expr="gte")
    due_to = django_filters.IsoDateTimeFilter(field_name="due_at", lookup_expr="lte")
    created_from = django_filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="gte")
    created_to = django_filters.IsoDateTimeFilter(field_name="created_at", lookup_expr="lte")
    scope = django_filters.ChoiceFilter(
        choices=[("own", "O'z topshiriqlarim"), ("group", "Telegram guruhlarim topshiriqlari")],
        method="filter_scope",
        label="own — rol bo'yicha ko'rinadiganlar, group — faqat guruh a'zoligi orqali ko'rinadiganlar",
    )

    class Meta:
        model = Task
        fields = [
            "status",
            "direction",
            "executor",
            "creator",
            "mahalla",
            "group",
            "requirement",
            "is_mayor_task",
            "is_extended",
        ]

    def filter_scope(self, queryset, name, value):
        own = services.visible_tasks(self.request.user).values("pk")
        if value == "own":
            return queryset.filter(pk__in=own)
        if value == "group":
            return queryset.exclude(pk__in=own)
        return queryset

    def filter_overdue(self, queryset, name, value):
        overdue = Q(due_at__lt=timezone.now()) & ~Q(status__in=CLOSED_STATUSES)
        return queryset.filter(overdue) if value else queryset.exclude(overdue)

    def filter_awaiting_me(self, queryset, name, value):
        if not value:
            return queryset
        user = self.request.user
        query = Q(pk__in=[])
        for principal in services.principals_for(user):
            query |= Q(executor=principal, status__in=[TaskStatus.NEW, *EXECUTION_STATUSES])
            if has_permission(principal, Perm.REVIEW_EVIDENCE):
                waiting = Q(status__in=REVIEW_STATUSES) & ~Q(executor=user)
                query |= waiting & (services.principal_visibility(principal) or Q())
            stages = [
                stage
                for stage, permission in (
                    (TaskStatus.DEPUTY_REVIEW, Perm.FIRST_SIGN),
                    (TaskStatus.FINAL_REVIEW, Perm.FINAL_SIGN),
                )
                if has_permission(principal, permission)
            ]
            if stages:
                query |= Q(status__in=stages) & (services.principal_visibility(principal) or Q())
        return queryset.filter(query)


@extend_schema_view(
    list=extend_schema(
        tags=["tasks"],
        summary="Topshiriqlar ro'yxati",
        parameters=[
            OpenApiParameter("full", bool, description="true — har bir topshiriq to'liq (hujjatlar, imzolar, tarix)")
        ],
    ),
    retrieve=extend_schema(tags=["tasks"], summary="Topshiriq tafsilotlari"),
)
class TaskViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Topshiriqlar va ularning ish jarayoni (qabul, hisobot, imzo, qaytarish, bekor qilish)."""

    filterset_class = TaskFilter
    search_fields = ["number", "title", "description", "executor__full_name"]
    ordering_fields = ["created_at", "due_at", "stage_due_at", "number", "status"]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Task.objects.none()
        qs = services.visible_tasks(self.request.user, include_groups=True).select_related(
            "executor", "creator", "direction__deputy", "mahalla", "group", "organization", "batch"
        )
        if self.action == "list" and not self._full():
            return qs.annotate(documents_count=Count("documents", distinct=True)).order_by("-created_at")
        return qs.order_by("-created_at").prefetch_related(
            Prefetch("documents__viewed_by"),
            Prefetch("signatures", queryset=Signature.objects.select_related("on_behalf_of")),
            "timeline",
            "comments",
            "delays",
            "criteria",
            "telegram_messages",
            Prefetch("submissions", queryset=Submission.objects.select_related("job")),
            "submissions__documents",
            "submissions__decisions",
            "submissions__analyses",
        )

    def _full(self) -> bool:
        return self.request is not None and self.request.query_params.get("full") in {"1", "true"}

    def get_serializer_class(self):
        if self.action == "list" and not self._full():
            return TaskListSerializer
        return TaskDetailSerializer

    def _detail(self, task, status_code=status.HTTP_200_OK):
        task = self.get_queryset().get(pk=task.pk)
        return Response(TaskDetailSerializer(task, context=self.get_serializer_context()).data, status=status_code)

    @extend_schema(
        tags=["tasks"],
        request=TaskCreateSerializer,
        responses={201: TaskDetailSerializer},
        summary="Topshiriq yaratish",
    )
    def create(self, request):
        serializer = TaskCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = services.create_task(request.user, serializer.validated_data)
        return self._detail(task, status.HTTP_201_CREATED)

    @extend_schema(tags=["tasks"], request=None, responses=TaskDetailSerializer, summary="Topshiriqni qabul qilish")
    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        return self._detail(services.accept_task(request.user, self.get_object()))

    @extend_schema(
        tags=["tasks"], request=SubmitReportSerializer, responses=TaskDetailSerializer, summary="Hisobotni topshirish"
    )
    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        serializer = SubmitReportSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = services.submit_report(request.user, self.get_object(), serializer.validated_data["report_text"])
        return self._detail(task)

    @extend_schema(
        tags=["tasks"], request=None, responses=TaskDetailSerializer, summary="Imzolash (birinchi yoki yakuniy)"
    )
    @action(detail=True, methods=["post"])
    def sign(self, request, pk=None):
        return self._detail(services.sign_task(request.user, self.get_object()))

    @extend_schema(
        tags=["tasks"],
        request=BulkSignSerializer,
        responses=TaskListSerializer(many=True),
        summary="Ommaviy yakuniy imzolash",
    )
    @action(detail=False, methods=["post"], url_path="bulk-sign")
    def bulk_sign(self, request):
        serializer = BulkSignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tasks = services.bulk_sign(request.user, serializer.validated_data["task_ids"])
        qs = self.get_queryset().filter(pk__in=[t.pk for t in tasks])
        return Response(TaskListSerializer(qs, many=True, context=self.get_serializer_context()).data)

    @extend_schema(
        tags=["tasks"], request=ReasonSerializer, responses=TaskDetailSerializer, summary="Tuzatish uchun qaytarish"
    )
    @action(detail=True, methods=["post"], url_path="return")
    def return_task(self, request, pk=None):
        serializer = ReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self._detail(services.return_task(request.user, self.get_object(), serializer.validated_data["reason"]))

    @extend_schema(tags=["tasks"], request=ReasonSerializer, responses=TaskDetailSerializer, summary="Bekor qilish")
    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        serializer = ReasonSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return self._detail(services.cancel_task(request.user, self.get_object(), serializer.validated_data["reason"]))

    @extend_schema(
        tags=["tasks"],
        request=ChangeDeadlineSerializer,
        responses=TaskDetailSerializer,
        summary="Ijro muddatini o'zgartirish",
    )
    @action(detail=True, methods=["post"], url_path="change-deadline")
    def change_deadline(self, request, pk=None):
        serializer = ChangeDeadlineSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = services.change_deadline(
            request.user,
            self.get_object(),
            serializer.validated_data["due_at"],
            serializer.validated_data["reason"],
        )
        return self._detail(task)

    @extend_schema(tags=["tasks"], methods=["GET"], responses=TaskCommentSerializer(many=True), summary="Izohlar")
    @extend_schema(
        tags=["tasks"],
        methods=["POST"],
        request=CommentCreateSerializer,
        responses={201: TaskCommentSerializer},
        summary="Izoh qo'shish",
    )
    @action(detail=True, methods=["get", "post"])
    def comments(self, request, pk=None):
        task = self.get_object()
        if request.method == "GET":
            return Response(TaskCommentSerializer(task.comments.all(), many=True).data)
        serializer = CommentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = services.add_comment(request.user, task, serializer.validated_data["text"])
        return Response(TaskCommentSerializer(comment).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=["documents"], methods=["GET"], responses=TaskDocumentSerializer(many=True), summary="Topshiriq hujjatlari"
    )
    @extend_schema(
        tags=["documents"],
        methods=["POST"],
        request={"multipart/form-data": DocumentUploadSerializer},
        responses={201: TaskDocumentSerializer},
        summary="Hujjat yuklash (multipart/form-data)",
    )
    @action(detail=True, methods=["get", "post"], parser_classes=[MultiPartParser, FormParser])
    def documents(self, request, pk=None):
        task = self.get_object()
        context = self.get_serializer_context()
        if request.method == "GET":
            context["current_document_ids"] = {d.pk for d in task.current_documents()}
            return Response(TaskDocumentSerializer(task.documents.all(), many=True, context=context).data)
        serializer = DocumentUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        document = services.upload_document(
            request.user,
            task,
            data["file"],
            channel=data["channel"],
            live_photo=data["live_photo"],
            captured_at=data.get("captured_at"),
            capture_location=data.get("capture_location", ""),
            original_file=data.get("original_file"),
        )
        return Response(TaskDocumentSerializer(document, context=context).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=["documents"],
        request=None,
        responses=TaskDocumentSerializer,
        summary="Hujjat ko'rildi deb belgilash",
        parameters=[OpenApiParameter("document_id", str, OpenApiParameter.PATH)],
    )
    @action(detail=True, methods=["post"], url_path=r"documents/(?P<document_id>[0-9a-f-]+)/view")
    def view_document(self, request, pk=None, document_id=None):
        task = self.get_object()
        document = get_object_or_404(task.documents, pk=document_id)
        services.mark_document_viewed(request.user, task, document)
        return Response(TaskDocumentSerializer(document, context=self.get_serializer_context()).data)

    @extend_schema(
        tags=["extensions"],
        responses=ExtensionRequestSerializer(many=True),
        summary="Topshiriq bo'yicha muddat so'rovlari",
    )
    @action(detail=True, methods=["get"], url_path="extension-requests")
    def extension_requests(self, request, pk=None):
        task = self.get_object()
        return Response(ExtensionRequestSerializer(task.extension_requests.all(), many=True).data)


# ---------------------------------------------------------------------------
# Extension requests
# ---------------------------------------------------------------------------
@extend_schema_view(
    list=extend_schema(tags=["extensions"], summary="Muddat uzaytirish so'rovlari"),
    retrieve=extend_schema(tags=["extensions"], summary="Muddat so'rovi"),
)
class ExtensionRequestViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = ExtensionRequestSerializer
    filterset_fields = ["status", "task"]
    ordering_fields = ["created_at", "requested_due_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return ExtensionRequest.objects.none()
        return ExtensionRequest.objects.filter(task__in=services.visible_tasks(self.request.user)).select_related(
            "task"
        )

    @extend_schema(
        tags=["extensions"],
        request=ExtensionCreateSerializer,
        responses={201: ExtensionRequestSerializer},
        summary="Muddat uzaytirish so'rovi yuborish",
    )
    def create(self, request):
        serializer = ExtensionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = get_object_or_404(services.visible_tasks(request.user), pk=serializer.validated_data["task"].pk)
        extension = services.create_extension(
            request.user, task, serializer.validated_data["requested_due_at"], serializer.validated_data["reason"]
        )
        return Response(ExtensionRequestSerializer(extension).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        tags=["extensions"],
        request=ExtensionOpinionSerializer,
        responses=ExtensionRequestSerializer,
        summary="O'rinbosar fikri",
    )
    @action(detail=True, methods=["post"])
    def opinion(self, request, pk=None):
        serializer = ExtensionOpinionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        extension = services.add_extension_opinion(
            request.user, self.get_object(), serializer.validated_data["opinion"]
        )
        return Response(ExtensionRequestSerializer(extension).data)

    @extend_schema(
        tags=["extensions"],
        request=ExtensionDecisionSerializer,
        responses=ExtensionRequestSerializer,
        summary="Yakuniy qaror (tasdiqlash / rad etish)",
    )
    @action(detail=True, methods=["post"])
    def decide(self, request, pk=None):
        serializer = ExtensionDecisionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        extension = services.decide_extension(
            request.user,
            self.get_object(),
            serializer.validated_data["approved"],
            serializer.validated_data["reason"],
        )
        return Response(ExtensionRequestSerializer(extension).data)


# ---------------------------------------------------------------------------
# Unclassified inbox
# ---------------------------------------------------------------------------
@extend_schema_view(
    list=extend_schema(
        tags=["inbox"],
        summary="Tasniflanmagan hujjatlar",
        parameters=[OpenApiParameter("attached", bool, description="true — biriktirilganlar ham ko'rsatiladi")],
    ),
    retrieve=extend_schema(tags=["inbox"], summary="Tasniflanmagan hujjat"),
)
class InboxDocumentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = InboxDocumentSerializer
    filterset_fields = ["direction", "group"]
    search_fields = ["name", "sender_name"]
    ordering_fields = ["received_at", "name"]

    def get_permissions(self):
        if self.action == "receive":
            return [IsTelegramBot()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return InboxDocument.objects.none()
        qs = services.inbox_for(self.request.user)
        if self.action == "list" and self.request.query_params.get("attached") not in {"true", "1"}:
            qs = qs.filter(attached_task__isnull=True)
        return qs

    @extend_schema(
        tags=["inbox"],
        request={"multipart/form-data": InboxReceiveSerializer},
        responses={201: InboxDocumentSerializer},
        summary="Telegram botdan hujjat qabul qilish (X-Bot-Secret)",
        auth=[],
    )
    @action(detail=False, methods=["post"], parser_classes=[MultiPartParser, FormParser])
    def receive(self, request):
        serializer = InboxReceiveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        known = seen(data["group_telegram_id"], data["message_id"])
        if known and known.inbox_document:  # the bot repeated the request
            return Response(InboxDocumentSerializer(known.inbox_document, context={"request": request}).data)
        document = services.receive_inbox_document(
            data["file"],
            sender_name=data["sender_name"],
            sender_telegram_id=data["sender_telegram_id"],
            direction=data["direction"],
            group=data["group"],
            chat_id=data["group_telegram_id"],
            message_id=data["message_id"],
            media_group_id=data["media_group_id"],
            caption=data["caption"],
        )
        log_message(
            chat_id=data["group_telegram_id"],
            message_id=data["message_id"],
            sender_id=data["sender_telegram_id"],
            sender_name=data["sender_name"],
            media_group_id=data["media_group_id"],
            text=data["caption"],
            sent_at=data.get("sent_at"),
            inbox_document=document,
        )
        return Response(
            InboxDocumentSerializer(document, context={"request": request}).data, status=status.HTTP_201_CREATED
        )

    @extend_schema(
        tags=["inbox"],
        request=InboxAttachSerializer,
        responses=TaskDocumentSerializer,
        summary="Hujjatni topshiriqqa biriktirish",
    )
    @action(detail=True, methods=["post"])
    def attach(self, request, pk=None):
        item = self.get_object()
        serializer = InboxAttachSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        task = get_object_or_404(services.visible_tasks(request.user), pk=serializer.validated_data["task"].pk)
        document = services.attach_inbox_document(request.user, item, task)
        return Response(TaskDocumentSerializer(document, context={"request": request}).data)


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
class DashboardView(APIView):
    """Foydalanuvchiga ko'rinadigan topshiriqlar bo'yicha umumiy statistika."""

    @extend_schema(tags=["dashboard"], summary="Dashboard statistikasi", responses={200: dict})
    def get(self, request):
        now = timezone.now()
        qs = services.visible_tasks(request.user)
        open_q = ~Q(status__in=CLOSED_STATUSES)

        by_status = {item["status"]: item["n"] for item in qs.values("status").annotate(n=Count("id"))}
        totals = qs.aggregate(
            total=Count("id"),
            overdue=Count("id", filter=open_q & Q(due_at__lt=now)),
            due_today=Count("id", filter=open_q & Q(due_at__date=timezone.localdate())),
            completed_on_time=Count("id", filter=Q(status=TaskStatus.COMPLETED, completed_at__lte=F("due_at"))),
            completed_late=Count("id", filter=Q(status=TaskStatus.COMPLETED, completed_at__gt=F("due_at"))),
            extended=Count("id", filter=Q(is_extended=True)),
            mayor_tasks=Count("id", filter=Q(is_mayor_task=True)),
        )
        by_direction = list(
            qs.values("direction_id", name=F("direction__name"))
            .annotate(
                total=Count("id"),
                completed=Count("id", filter=Q(status=TaskStatus.COMPLETED)),
                overdue=Count("id", filter=open_q & Q(due_at__lt=now)),
            )
            .order_by("name")
        )
        top_executors = list(
            qs.values("executor_id", name=F("executor__full_name"))
            .annotate(
                total=Count("id"),
                completed=Count("id", filter=Q(status=TaskStatus.COMPLETED)),
                overdue=Count("id", filter=open_q & Q(due_at__lt=now)),
            )
            .order_by("-overdue", "-total")[:10]
        )
        pending_extensions = ExtensionRequest.objects.filter(
            task__in=qs, status__in=[ExtensionStatus.DEPUTY_REVIEW, ExtensionStatus.FINAL_REVIEW]
        ).count()
        inbox = services.inbox_for(request.user).filter(attached_task__isnull=True).count()

        completed = totals["completed_on_time"] + totals["completed_late"]
        return Response(
            {
                **totals,
                "by_status": {choice: by_status.get(choice, 0) for choice in TaskStatus.values},
                "on_time_rate": round(totals["completed_on_time"] * 100 / completed, 1) if completed else None,
                "by_direction": [{**row, "direction_id": str(row["direction_id"])} for row in by_direction],
                "top_executors": [{**row, "executor_id": str(row["executor_id"])} for row in top_executors],
                "pending_extensions": pending_extensions,
                "unclassified_documents": inbox,
                "generated_at": now,
            }
        )
