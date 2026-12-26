from django.db import transaction
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import permissions, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.audit.models import AuditCategory
from apps.bot.views import BotView, find_task
from apps.core.exceptions import WorkflowError, WorkflowForbidden
from apps.core.permissions import Perm, has_permission
from apps.organization.models import TelegramGroup
from apps.tasks import services
from apps.tasks.models import CLOSED_STATUSES, Task

from . import intake, portfolio, progress, protocols, rating, replies
from .candidates import mahalla_of, own_tasks, sender_of
from .models import Intake, Portfolio, Protocol
from .serializers import (
    GroupConfirmSerializer,
    GroupIntakeSerializer,
    MarkProtocolSerializer,
    ProtocolDecisionSerializer,
    QuantitySerializer,
    RatingQuerySerializer,
    RatingSerializer,
    RouteSerializer,
    TaskMonitoringSerializer,
)

CONFIRMERS = (Perm.REVIEW_EVIDENCE, Perm.FIRST_SIGN, Perm.FINAL_SIGN)


# ---------------------------------------------------------------------------
# Web (JWT)
# ---------------------------------------------------------------------------
def _confirmer(user: User, task: Task) -> services.Actor:
    """Who may confirm a quantity or a protocol: a reviewer, a signer or the author, never the executor."""
    message = "Hajm va bayonnomani tekshiruvchi xodim tasdiqlaydi."
    if user.pk == task.executor_id:
        raise WorkflowForbidden(message)
    return services.resolve_actor(
        user,
        task,
        lambda p: (
            p.pk != task.executor_id
            and (p.pk == task.creator_id or any(has_permission(p, code) for code in CONFIRMERS))
        ),
        message,
    )


def _may_confirm(user: User, task: Task) -> bool:
    try:
        _confirmer(user, task)
    except WorkflowForbidden:
        return False
    return task.status not in CLOSED_STATUSES


class TaskView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def task(self) -> Task:
        tasks = services.visible_tasks(self.request.user, include_groups=True)
        return get_object_or_404(tasks.select_related("mahalla", "direction", "group"), pk=self.kwargs["pk"])

    def open_task(self) -> tuple[Task, services.Actor]:
        task = self.task()
        actor = _confirmer(self.request.user, task)
        if task.status in CLOSED_STATUSES:
            raise WorkflowError("Topshiriq yopilgan, ma'lumotlarini o'zgartirib bo'lmaydi.")
        return task, actor

    def data(self, serializer_class) -> dict:
        serializer = serializer_class(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def answer(self, task: Task) -> Response:
        task = Task.objects.get(pk=task.pk)
        context = {"request": self.request, "can_confirm": _may_confirm(self.request.user, task)}
        return Response(TaskMonitoringSerializer(task, context=context).data)


class TaskMonitoringView(TaskView):
    @extend_schema(
        tags=["monitoring"],
        responses=TaskMonitoringSerializer,
        summary="Topshiriq ijrosi: foiz, hajm, bayonnomalar, PDF jamlanma",
    )
    def get(self, request, pk):
        return self.answer(self.task())


class ConfirmQuantityView(TaskView):
    @extend_schema(
        tags=["monitoring"],
        request=QuantitySerializer,
        responses=TaskMonitoringSerializer,
        summary="Bajarilgan hajmni tasdiqlash",
    )
    def post(self, request, pk):
        amount = self.data(QuantitySerializer)["quantity"]
        task, actor = self.open_task()
        with transaction.atomic():
            Task.objects.filter(pk=task.pk).update(confirmed_qty=amount)
            text = f"{progress.show(amount)} {task.unit}".strip() if amount is not None else "Tasdiq bekor qilindi"
            services.record_event(
                task, actor, "Bajarilgan hajm tasdiqlandi", reason=text, category=AuditCategory.REVIEW
            )
        return self.answer(task)


class MarkProtocolView(TaskView):
    @extend_schema(
        tags=["monitoring"],
        request=MarkProtocolSerializer,
        responses=TaskMonitoringSerializer,
        summary="Topshiriq hujjatini bayonnoma deb belgilash",
    )
    def post(self, request, pk):
        document_id = self.data(MarkProtocolSerializer)["document"]
        task, actor = self.open_task()
        document = get_object_or_404(task.documents, pk=document_id)
        with transaction.atomic():
            protocols.mark_document(document, request.user)
            services.record_event(
                task, actor, "Bayonnoma tasdiqlandi", reason=document.name, category=AuditCategory.REVIEW
            )
        return self.answer(task)


class ProtocolDecisionView(TaskView):
    @extend_schema(
        tags=["monitoring"],
        request=ProtocolDecisionSerializer,
        responses=TaskMonitoringSerializer,
        summary="Bayonnoma topshiriqni tasdiqlaydimi: ha yoki yo'q",
    )
    def post(self, request, pk):
        data = self.data(ProtocolDecisionSerializer)
        task, actor = self.open_task()
        with transaction.atomic():
            linked = protocols.for_task(task).values("pk")
            protocol = get_object_or_404(
                Protocol.objects.select_for_update().filter(pk__in=linked), pk=data["protocol"]
            )
            if protocol.status in {Protocol.Status.QUEUED, Protocol.Status.RUNNING}:
                raise WorkflowError("Bayonnoma hozir o'qilmoqda, bir necha daqiqadan keyin urinib ko'ring.")
            if data["confirmed"]:
                protocols.confirm(protocol, task)
            else:
                protocols.reject(protocol, task)
            services.record_event(
                task,
                actor,
                "Bayonnoma tasdiqlandi" if data["confirmed"] else "Bayonnoma rad etildi",
                reason=f"№{protocol.number}" if protocol.number else "",
                category=AuditCategory.REVIEW,
            )
        return self.answer(task)


class PortfolioView(TaskView):
    @extend_schema(
        tags=["monitoring"],
        request=None,
        responses={202: TaskMonitoringSerializer},
        summary="Yopilgan topshiriq PDF jamlanmasini qayta tayyorlash",
    )
    def post(self, request, pk):
        task = self.task()
        if task.status not in CLOSED_STATUSES:
            raise WorkflowError("PDF jamlanma topshiriq yakunlangach tayyorlanadi.")
        if not services.supervised_tasks(request.user).filter(pk=task.pk).exists():
            raise WorkflowForbidden("PDF jamlanmani qayta tayyorlashga ruxsat yo'q.")
        waiting = [Portfolio.Status.QUEUED, Portfolio.Status.RUNNING]
        if not Portfolio.objects.filter(task=task, status__in=waiting).exists():
            with transaction.atomic():
                portfolio.enqueue(task)
        response = self.answer(task)
        response.status_code = status.HTTP_202_ACCEPTED
        return response


class RatingView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    @extend_schema(
        tags=["monitoring"],
        responses=RatingSerializer,
        summary="Mahallalar reytingi: umumiy yoki bitta umumiy topshiriq bo'yicha",
        parameters=[
            OpenApiParameter("batch", str, description="Umumiy topshiriq. Berilmasa: hamma joriy topshiriqlar"),
            OpenApiParameter("direction", str),
            OpenApiParameter("group", str),
        ],
    )
    def get(self, request):
        if not any(has_permission(p, Perm.VIEW_ANALYTICS) for p in services.principals_for(request.user)):
            raise WorkflowForbidden("Reytingni ko'rishga ruxsat yo'q.")
        serializer = RatingQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        filters = serializer.validated_data
        tasks = services.supervised_tasks(request.user).filter(**filters)
        if "batch" not in filters:
            tasks = rating.current(tasks)
        return Response(RatingSerializer(rating.rank(tasks)).data)


# ---------------------------------------------------------------------------
# Bot service (X-Bot-Secret)
# ---------------------------------------------------------------------------
def _monitored(chat_id: str) -> TelegramGroup | None:
    return TelegramGroup.objects.filter(
        telegram_id=chat_id, status=TelegramGroup.Status.ACTIVE, monitoring=True
    ).first()


@extend_schema(
    tags=["bot"],
    request=RouteSerializer,
    responses={200: dict},
    summary="Guruhga tashlangan fayl bilan nima qilish kerak: intake, legacy yoki link (X-Bot-Secret)",
    auth=[],
)
class RouteView(BotView):
    serializer_class = RouteSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        return Response({"mode": self._mode(data)})

    @staticmethod
    def _mode(data) -> str:
        group = _monitored(data["chat_id"])
        if group is None:
            return "legacy"
        user = sender_of(data["telegram_id"])
        if user is None:
            # Someone without a profile may still answer a task post, as before.
            return "legacy" if data["has_hint"] else "link"
        if mahalla_of(user) or own_tasks(user, Task.objects.filter(group=group)).exists():
            return "intake"
        return "legacy"  # employees of the hokimiyat


@extend_schema(
    tags=["bot"],
    request={"multipart/form-data": GroupIntakeSerializer},
    responses={202: dict},
    summary="Monitoring guruhidagi rasm yoki hujjatni navbatga qo'yish (X-Bot-Secret)",
    auth=[],
)
class GroupIntakeView(BotView):
    serializer_class = GroupIntakeSerializer
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        group = _monitored(data["chat_id"])
        sender = sender_of(data["sender_telegram_id"])
        if group is None or sender is None:
            raise WorkflowError("Guruh yoki yuboruvchi monitoringga ulanmagan.", 409)
        try:
            hint = find_task(data, sender)
        except WorkflowError:
            hint = None  # an answer is only a hint, the file is sorted anyway
        row = intake.receive(group, sender, data["file"], data, hint)
        return Response({"intake": row.pk}, status=status.HTTP_202_ACCEPTED)


@extend_schema(
    tags=["bot"],
    request=GroupConfirmSerializer,
    responses={200: dict},
    summary="Rais tugma bilan topshiriqni tanladi (X-Bot-Secret)",
    auth=[],
)
class GroupConfirmView(BotView):
    serializer_class = GroupConfirmSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        row = get_object_or_404(
            Intake.objects.select_related("sender", "group"), pk=data["intake"], group__telegram_id=data["chat_id"]
        )
        if data["kind"] == "p":
            get_object_or_404(Protocol, intake=row)
            text, task = protocols.confirm_by_sender(row, data["telegram_id"], data["task"])
        else:
            text, task = intake.confirm(row, data["telegram_id"], data["task"])
        buttons = replies.submit_buttons(task) if task else None
        return Response({"text": text, "submit_task": str(task.pk) if buttons else None})


@extend_schema(
    tags=["bot"],
    request=RouteSerializer,
    responses={200: dict},
    summary="/reyting buyrug'i: guruh reytingi matnlari (X-Bot-Secret)",
    auth=[],
)
class GroupRatingView(BotView):
    serializer_class = RouteSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        group = _monitored(serializer.validated_data["chat_id"])
        return Response({"monitored": group is not None, "messages": rating.group_messages(group) if group else []})
