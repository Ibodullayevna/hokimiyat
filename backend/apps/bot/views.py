import re

from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from apps.accounts.models import User
from apps.ai.models import AISettings
from apps.core.exceptions import WorkflowError, WorkflowForbidden
from apps.core.permissions import IsTelegramBot, Perm, users_with_permission
from apps.monitoring import candidates
from apps.organization.models import TelegramGroup
from apps.tasks import review
from apps.tasks import services as task_services
from apps.tasks.models import (
    CLOSED_STATUSES,
    EXECUTION_STATUSES,
    DocumentChannel,
    DocumentRequirement,
    ReviewMode,
    Task,
    TaskStatus,
)
from apps.tasks.serializers import TaskDocumentSerializer

from . import messages
from .models import Notification, TaskGroupMessage, TelegramGroupMember, TelegramMessage
from .serializers import (
    BotGroupSerializer,
    BotTaskCreateSerializer,
    BotTaskOptionsSerializer,
    BotTaskSerializer,
    BotUserSerializer,
    GroupChatSerializer,
    GroupLinkSerializer,
    GroupMemberSerializer,
    GroupMemberSyncSerializer,
    GroupSubmitSerializer,
    GroupSyncSerializer,
    GroupTextSerializer,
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
        known = messages.seen(data["chat_id"], data["message_id"])
        if known and known.document:
            return Response(_upload_result(known.task, known.document, request), status=status.HTTP_200_OK)
        task = find_task(data)
        with transaction.atomic():
            document = task_services.upload_group_document(
                task,
                data["file"],
                sender_telegram_id=data["sender_telegram_id"],
                sender_name=data["sender_name"],
                chat_id=data["chat_id"],
            )
            messages.log_message(
                chat_id=data["chat_id"],
                message_id=data["message_id"],
                sender_id=data["sender_telegram_id"],
                sender_name=data["sender_name"],
                media_group_id=data["media_group_id"],
                text=data["caption"],
                sent_at=data.get("sent_at"),
                task=task,
                document=document,
            )
        return Response(_upload_result(task, document, request), status=status.HTTP_201_CREATED)


def find_task(data, sender: User | None = None) -> Task:
    """By the message replied to, or by the number in the text. The bot never guesses."""
    sender = sender or User.objects.filter(telegram_id=data["sender_telegram_id"], is_active=True).first()
    if data.get("reply_to_message_id"):
        reply = {"chat_id": data["chat_id"], "message_id": data["reply_to_message_id"]}
        for model in (TaskGroupMessage, TelegramMessage):
            message = model.objects.select_related("task__group").filter(**reply).first()
            if message and message.task:
                return _own_part(message.task, sender)
            if message and getattr(message, "batch", None):
                # One post for all mahallas: the sender's own task is meant.
                if sender is None:
                    raise WorkflowError(
                        "Telegram hisobingiz tizimga ulanmagan. Botga /start yozib, telefon raqamingizni yuboring.", 403
                    )
                task = candidates.task_in_batch(message.batch, sender, data["chat_id"])
                if task is None:
                    raise WorkflowError("Bu umumiy topshiriq bo'yicha sizga biriktirilgan ish topilmadi.", 404)
                return task
    match = TASK_NUMBER_RE.search(data.get("task_number") or "")
    if match:
        task = (
            Task.objects.select_related("group")
            .filter(number=match.group(0).upper(), group__telegram_id=data["chat_id"])
            .first()
        )
        if task:
            return _own_part(task, sender)
    raise WorkflowError("Topshiriq topilmadi. Rasmni topshiriq xabariga javob (reply) qilib yuboring.", 404)


def _own_part(task: Task, sender: User | None) -> Task:
    """In a monitored group of many mahallas a head cannot add files to another mahalla's task."""
    if sender is None or not task.group.monitoring or not candidates.belongs_to_other(task, sender):
        return task
    own = candidates.task_in_batch(task.batch, sender, task.group.telegram_id) if task.batch_id else None
    if own is None:
        raise WorkflowError(f"{task.number} boshqa mahallaning topshirig'i.", 403)
    return own


def _upload_result(task: Task, document, request) -> dict:
    task.refresh_from_db()
    return {
        "task_id": task.pk,
        "task_number": task.number,
        "document": TaskDocumentSerializer(document, context={"request": request}).data,
        "needs_submit": task.review_mode == ReviewMode.AI and task.status in EXECUTION_STATUSES,
        "auto_submit_minutes": AISettings.load().auto_submit_minutes if task.auto_submit_at else 0,
    }


def _group_task(chat_id: str, task_id, telegram_id: str) -> Task:
    """A task of this very group: a button pressed in one chat cannot touch another group's task."""
    task = get_object_or_404(Task.objects.select_related("group"), pk=task_id, group__telegram_id=chat_id)
    sender = User.objects.filter(telegram_id=telegram_id, is_active=True).first()
    if sender and task.group.monitoring and candidates.belongs_to_other(task, sender):
        raise WorkflowForbidden(f"{task.number} boshqa mahallaning topshirig'i.")
    return task


def _open_group_tasks(chat_id: str):
    return Task.objects.filter(group__telegram_id=chat_id, group__status=TelegramGroup.Status.ACTIVE).filter(
        Q(status__in=EXECUTION_STATUSES) | Q(status=TaskStatus.NEW, review_mode=ReviewMode.AI)
    )


@extend_schema(
    tags=["bot"],
    request=GroupTextSerializer,
    responses={200: dict},
    summary="Guruhdagi matnli hisobot (topshiriq xabariga javob) (X-Bot-Secret)",
    auth=[],
)
class GroupTextView(BotView):
    serializer_class = GroupTextSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        if not messages.seen(data["chat_id"], data["message_id"]):
            task = find_task(data)
            with transaction.atomic():
                task_services.add_group_text(
                    task, data["text"], chat_id=data["chat_id"], sender_telegram_id=data["sender_telegram_id"]
                )
                messages.log_message(
                    chat_id=data["chat_id"],
                    message_id=data["message_id"],
                    sender_id=data["sender_telegram_id"],
                    sender_name=data["sender_name"],
                    text=data["text"],
                    sent_at=data.get("sent_at"),
                    task=task,
                )
        task = messages.seen(data["chat_id"], data["message_id"]).task
        return Response({"task_id": str(task.pk), "task_number": task.number, "needs_submit": True})


@extend_schema(
    tags=["bot"],
    request=GroupChatSerializer,
    responses=BotTaskSerializer(many=True),
    summary="Guruhning ochiq topshiriqlari: qaysi biriga tegishli deb so'rash uchun (X-Bot-Secret)",
    auth=[],
)
class GroupOpenTasksView(BotView):
    serializer_class = GroupChatSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tasks = _open_group_tasks(serializer.validated_data["chat_id"]).order_by("due_at")[:20]
        return Response(BotTaskSerializer(tasks, many=True).data)


@extend_schema(
    tags=["bot"],
    request=GroupLinkSerializer,
    responses={200: dict},
    summary="Topshirig'i aniq bo'lmagan faylni tanlangan topshiriqqa bog'lash (X-Bot-Secret)",
    auth=[],
)
class GroupLinkView(BotView):
    serializer_class = GroupLinkSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        task = _group_task(data["chat_id"], data["task"], data["telegram_id"])
        source = get_object_or_404(TelegramMessage, chat_id=data["chat_id"], message_id=data["message_id"])
        if source.telegram_user_id != data["telegram_id"]:
            raise WorkflowForbidden("Topshiriqni faylni yuborgan kishi tanlaydi.")
        album = TelegramMessage.objects.filter(chat_id=data["chat_id"], task=None, inbox_document__isnull=False)
        if source.media_group_id:
            album = album.filter(media_group_id=source.media_group_id, telegram_user_id=data["telegram_id"])
        else:
            album = album.filter(pk=source.pk)
        count = 0
        for message in album.select_related("inbox_document"):
            if message.inbox_document.attached_task_id is None:
                task_services.attach_from_group(message.inbox_document, task, sender_telegram_id=data["telegram_id"])
                count += 1
        task.refresh_from_db()
        return Response(
            {
                "task_id": str(task.pk),
                "task_number": task.number,
                "files": count,
                "needs_submit": task.review_mode == ReviewMode.AI and task.status in EXECUTION_STATUSES,
            }
        )


@extend_schema(
    tags=["bot"],
    request=GroupSubmitSerializer,
    responses=BotTaskSerializer,
    summary="«Hisobotni yuborish» tugmasi (X-Bot-Secret)",
    auth=[],
)
class GroupSubmitView(BotView):
    serializer_class = GroupSubmitSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        task = _group_task(data["chat_id"], data["task"], data["telegram_id"])
        user = User.objects.filter(telegram_id=data["telegram_id"], is_active=True).first()
        if user is None:
            # Someone without a profile may send the report only if they contributed to it.
            if not task.telegram_messages.filter(telegram_user_id=data["telegram_id"]).exists():
                raise WorkflowForbidden("Hisobotni fayl yuborgan a'zo yoki mas'ul ijrochi yuboradi.")
        task = review.submit(user, task, channel=DocumentChannel.TELEGRAM, sender_name=data["full_name"])
        return Response(BotTaskSerializer(task).data)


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
