import re

from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from apps.accounts.models import User
from apps.core.exceptions import WorkflowError
from apps.core.permissions import IsTelegramBot, Perm, users_with_permission
from apps.organization.models import TelegramGroup
from apps.tasks import services as task_services
from apps.tasks.models import CLOSED_STATUSES, DocumentRequirement, Task
from apps.tasks.serializers import TaskDocumentSerializer

from .models import Notification, TaskGroupMessage, TelegramGroupMember
from .serializers import (
    BotGroupSerializer,
    BotTaskCreateSerializer,
    BotTaskOptionsSerializer,
    BotTaskSerializer,
    BotUserSerializer,
    GroupMemberSerializer,
    GroupMemberSyncSerializer,
    GroupSyncSerializer,
    GroupUploadResultSerializer,
    GroupUploadSerializer,
    NotificationSerializer,
    UnreadCountSerializer,
)

TASK_NUMBER_RE = re.compile(r"\bT-\d{5,}\b", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Notifications (JWT, the current user's own)
# ---------------------------------------------------------------------------
@extend_schema_view(
    list=extend_schema(
        tags=["notifications"],
        summary="Mening bildirishnomalarim",
        parameters=[OpenApiParameter("unread", bool, description="true — faqat o'qilmaganlar")],
    ),
    retrieve=extend_schema(tags=["notifications"], summary="Bildirishnoma"),
)
class NotificationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Notification.objects.none()
        qs = Notification.objects.filter(recipient=self.request.user).select_related("task")
        if self.action == "list" and self.request.query_params.get("unread") in {"true", "1"}:
            qs = qs.filter(read_at__isnull=True)
        return qs

    @extend_schema(tags=["notifications"], request=None, responses=NotificationSerializer, summary="O'qildi")
    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        notification = self.get_object()
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at"])
        return Response(NotificationSerializer(notification).data)

    @extend_schema(tags=["notifications"], request=None, responses=UnreadCountSerializer, summary="Hammasi o'qildi")
    @action(detail=False, methods=["post"], url_path="read-all")
    def read_all(self, request):
        Notification.objects.filter(recipient=request.user, read_at__isnull=True).update(read_at=timezone.now())
        return Response({"unread": 0})

    @extend_schema(tags=["notifications"], responses=UnreadCountSerializer, summary="O'qilmaganlar soni")
    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request):
        count = Notification.objects.filter(recipient=request.user, read_at__isnull=True).count()
        return Response({"unread": count})


# ---------------------------------------------------------------------------
# Bot service endpoints (X-Bot-Secret)
# ---------------------------------------------------------------------------
class BotView(generics.GenericAPIView):
    authentication_classes = []
    permission_classes = [IsTelegramBot]


@extend_schema(
    tags=["bot"],
    request=GroupSyncSerializer,
    responses=BotGroupSerializer,
    summary="Bot guruhga qo'shildi / chiqarildi (X-Bot-Secret)",
    description=(
        "Bot guruhga qo'shilganda guruh `PENDING` holatida ro'yxatga olinadi. Administrator web'da "
        "yo'nalishni tanlab `ACTIVE` qilgach, topshiriqlar shu guruhga yuboriladi. Bot chiqarilsa — `DISABLED`."
    ),
    auth=[],
)
class GroupSyncView(BotView):
    serializer_class = GroupSyncSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        title = data["title"].strip() or f"Guruh {data['chat_id']}"
        group = TelegramGroup.objects.filter(telegram_id=data["chat_id"]).first()
        if group is None:
            if data["event"] == "left":
                return Response(status=status.HTTP_204_NO_CONTENT)
            group = TelegramGroup.objects.create(
                telegram_id=data["chat_id"], name=title, status=TelegramGroup.Status.PENDING
            )
        else:
            fields = []
            if data["title"].strip() and group.name != title:
                group.name = title
                fields.append("name")
            if data["event"] == "left" and group.status != TelegramGroup.Status.DISABLED:
                group.status = TelegramGroup.Status.DISABLED
                fields.append("status")
            elif data["event"] == "joined" and group.status == TelegramGroup.Status.DISABLED:
                group.status = TelegramGroup.Status.PENDING
                fields.append("status")
            if fields:
                group.save(update_fields=[*fields, "updated_at"])
        return Response(BotGroupSerializer(group).data)


@extend_schema(
    tags=["bot"],
    request=GroupMemberSyncSerializer,
    responses=GroupMemberSerializer,
    summary="Guruh a'zosini qayd etish (X-Bot-Secret)",
    auth=[],
)
class GroupMemberSyncView(BotView):
    serializer_class = GroupMemberSyncSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        group = get_object_or_404(TelegramGroup, telegram_id=data["chat_id"])
        defaults = {"is_active": data["active"], "last_seen_at": timezone.now()}
        if data["full_name"]:
            defaults["full_name"] = data["full_name"]
        if data["username"]:
            defaults["username"] = data["username"]
        member, _ = TelegramGroupMember.objects.update_or_create(
            group=group, telegram_id=data["telegram_id"], defaults=defaults
        )
        return Response(GroupMemberSerializer(member).data)


@extend_schema(
    tags=["bot"],
    request={"multipart/form-data": GroupUploadSerializer},
    responses={201: GroupUploadResultSerializer},
    summary="Guruhdagi rasm/hujjatni topshiriqqa biriktirish (X-Bot-Secret)",
    description=(
        "Guruh a'zosi bot yuborgan topshiriq xabariga javob (reply) qilib rasm yoki hujjat yuborganda bot shu "
        "endpointni chaqiradi. Topshiriq `reply_to_message_id` yoki izohdagi `T-00012` raqami bo'yicha topiladi."
    ),
    auth=[],
)
class GroupUploadView(BotView):
    serializer_class = GroupUploadSerializer
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        task = self._find_task(data)
        document = task_services.upload_group_document(
            task,
            data["file"],
            sender_telegram_id=data["sender_telegram_id"],
            sender_name=data["sender_name"],
            chat_id=data["chat_id"],
        )
        body = {
            "task_id": task.pk,
            "task_number": task.number,
            "document": TaskDocumentSerializer(document, context={"request": request}).data,
        }
        return Response(body, status=status.HTTP_201_CREATED)

    def _find_task(self, data) -> Task:
        if data.get("reply_to_message_id"):
            message = (
                TaskGroupMessage.objects.select_related("task__group")
                .filter(chat_id=data["chat_id"], message_id=data["reply_to_message_id"])
                .first()
            )
            if message:
                return message.task
        match = TASK_NUMBER_RE.search(data.get("task_number") or "")
        if match:
            task = (
                Task.objects.select_related("group")
                .filter(number=match.group(0).upper(), group__telegram_id=data["chat_id"])
                .first()
            )
            if task:
                return task
        raise WorkflowError("Topshiriq topilmadi. Rasmni topshiriq xabariga javob (reply) qilib yuboring.", 404)


@extend_schema(
    tags=["bot"],
    responses=BotUserSerializer,
    summary="Telegram foydalanuvchisi: profil va faol topshiriqlar (X-Bot-Secret)",
    parameters=[OpenApiParameter("telegram_id", str, OpenApiParameter.PATH)],
    auth=[],
)
class BotUserView(BotView):
    serializer_class = BotUserSerializer

    def get(self, request, telegram_id: str):
        user = User.objects.filter(telegram_id=telegram_id, is_active=True).first()
        if user is None:
            return Response(
                {
                    "linked": False,
                    "full_name": None,
                    "role": None,
                    "can_create_task": False,
                    "unread_notifications": 0,
                    "tasks": [],
                }
            )
        tasks = (
            task_services.visible_tasks(user)
            .exclude(status__in=CLOSED_STATUSES)
            .filter(executor=user)
            .order_by("due_at")[:20]
        )
        if not tasks:
            tasks = task_services.visible_tasks(user).exclude(status__in=CLOSED_STATUSES).order_by("due_at")[:20]
        data = {
            "linked": True,
            "full_name": user.full_name,
            "role": user.role_name,
            "can_create_task": task_services.creatable_directions(user).exists(),
            "unread_notifications": Notification.objects.filter(recipient=user, read_at__isnull=True).count(),
            "tasks": list(tasks),
        }
        return Response(BotUserSerializer(data).data)


def _linked_user(telegram_id: str) -> User:
    user = User.objects.filter(telegram_id=telegram_id, is_active=True).first()
    if user is None:
        raise WorkflowError("Telegram hisobingiz tizimga bog'lanmagan. /start ni bosing.", 403)
    return user


@extend_schema(
    tags=["bot"],
    responses=BotTaskOptionsSerializer,
    summary="Botda topshiriq yaratish uchun tanlovlar (X-Bot-Secret)",
    description="Foydalanuvchi topshiriq bera oladigan yo'nalishlar, ularning ijrochilari va faol guruhlari.",
    parameters=[OpenApiParameter("telegram_id", str, OpenApiParameter.PATH)],
    auth=[],
)
class BotTaskOptionsView(BotView):
    serializer_class = BotTaskOptionsSerializer

    def get(self, request, telegram_id: str):
        directions = list(task_services.creatable_directions(_linked_user(telegram_id)))
        if not directions:
            raise WorkflowError("Topshiriq yaratishga ruxsat yo'q.", 403)
        executors: dict = {}
        for employee in users_with_permission(Perm.ACCEPT_TASK):
            executors.setdefault(employee.direction_id, []).append(employee)
        groups: dict = {}
        for group in TelegramGroup.objects.filter(status=TelegramGroup.Status.ACTIVE, direction__in=directions):
            groups.setdefault(group.direction_id, []).append(group)
        data = {
            "directions": [
                {
                    "id": direction.pk,
                    "name": direction.name,
                    "executors": executors.get(direction.pk, []),
                    "groups": groups.get(direction.pk, []),
                }
                for direction in directions
            ],
            "requirements": [{"value": value, "label": label} for value, label in DocumentRequirement.choices],
        }
        return Response(BotTaskOptionsSerializer(data).data)


@extend_schema(
    tags=["bot"],
    request=BotTaskCreateSerializer,
    responses={201: BotTaskSerializer},
    summary="Botdan topshiriq yaratish (X-Bot-Secret)",
    description="Topshiriq `telegram_id` egasi nomidan, uning ruxsatlari bilan yaratiladi.",
    auth=[],
)
class BotTaskCreateView(BotView):
    serializer_class = BotTaskCreateSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        task = task_services.create_task(_linked_user(data.pop("telegram_id")), data, channel="TELEGRAM")
        return Response(BotTaskSerializer(task).data, status=status.HTTP_201_CREATED)
