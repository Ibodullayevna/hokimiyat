from datetime import timedelta
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone

from apps.accounts.models import User
from apps.core.permissions import Role
from apps.core.testing import APITestBase
from apps.organization.models import TelegramGroup
from apps.tasks.models import Task

from .models import Notification, TaskGroupMessage, TelegramGroupMember

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
BOT = {"HTTP_X_BOT_SECRET": "bot-secret"}

TELEGRAM = {
    "TELEGRAM_BOT_TOKEN": "123:abc",
    "TELEGRAM_SEND_ASYNC": False,
    "TELEGRAM_NOTIFICATIONS_ENABLED": True,
    "TELEGRAM_BOT_USERNAME": "qorakol_bot",
    "TELEGRAM_MINIAPP_SHORT_NAME": "app",
    "TELEGRAM_WEBAPP_URL": "https://hokimiyat.example/tg",
}


def photo(name="photo.png"):
    return SimpleUploadedFile(name, PNG, content_type="image/png")


class FakeTelegram:
    def __init__(self):
        self.calls = []
        self.next_id = 100

    def __call__(self, method, payload):
        self.calls.append((method, payload))
        self.next_id += 1
        return {"message_id": self.next_id}

    def to(self, chat_id):
        return [p for m, p in self.calls if m == "sendMessage" and str(p["chat_id"]) == str(chat_id)]


@override_settings(**TELEGRAM)
class BotTestBase(APITestBase):
    def setUp(self):
        super().setUp()
        self.telegram = FakeTelegram()
        patcher = mock.patch("apps.bot.telegram_api.call", self.telegram)
        patcher.start()
        self.addCleanup(patcher.stop)

    def create_task_committed(self, **kwargs):
        with self.captureOnCommitCallbacks(execute=True):
            return self.create_task(**kwargs)

    def accept(self, task):
        self.auth(self.executor)
        response = self.client.post(f"/api/v1/tasks/{task['id']}/accept/")
        self.assertEqual(response.status_code, 200, response.content)


class TaskCreatedTests(BotTestBase):
    def test_new_task_is_posted_to_group_and_executor_notified(self):
        self.executor.telegram_id = "555"
        self.executor.save()
        task = self.create_task_committed(requirement="PHOTO")

        [post] = self.telegram.to(self.group.telegram_id)
        self.assertIn(task["number"], post["text"])
        self.assertIn("javob (reply)", post["text"])
        button = post["reply_markup"]["inline_keyboard"][0][0]
        self.assertEqual(button["url"], f"https://t.me/qorakol_bot/app?startapp=task_{task['id']}")
        self.assertTrue(TaskGroupMessage.objects.filter(task_id=task["id"], chat_id=self.group.telegram_id).exists())

        [dm] = self.telegram.to("555")
        self.assertEqual(
            dm["reply_markup"]["inline_keyboard"][0][0]["web_app"]["url"],
            f"https://hokimiyat.example/tg/tasks/{task['id']}",
        )
        notification = Notification.objects.get(recipient=self.executor)
        self.assertEqual(notification.kind, Notification.Kind.TASK_ASSIGNED)
        self.assertTrue(notification.telegram_sent)

    def test_live_photo_task_has_camera_button(self):
        self.create_task_committed(requirement="LIVE_PHOTO")
        [post] = self.telegram.to(self.group.telegram_id)
        self.assertIn("jonli foto", post["text"])
        self.assertEqual(post["reply_markup"]["inline_keyboard"][0][0]["text"], "📸 Jonli foto yuborish")

    def test_pending_group_gets_nothing(self):
        self.group.status = TelegramGroup.Status.PENDING
        self.group.save()
        self.create_task_committed()
        self.assertEqual(self.telegram.to(self.group.telegram_id), [])

    @override_settings(TELEGRAM_BOT_TOKEN="")
    def test_without_token_only_in_app_notification(self):
        self.create_task_committed()
        self.assertEqual(self.telegram.calls, [])
        self.assertEqual(Notification.objects.filter(recipient=self.executor).count(), 1)

    def test_telegram_failure_does_not_break_creation(self):
        with mock.patch("apps.bot.telegram_api.call", side_effect=RuntimeError("down")):
            task = self.create_task_committed()
        self.assertEqual(task["status"], "NEW")

    def test_workflow_notifications(self):
        task = self.create_task_committed()
        with self.captureOnCommitCallbacks(execute=True):
            self.accept(task)
        self.assertTrue(Notification.objects.filter(recipient=self.mayor, kind="TASK_ACCEPTED").exists())

        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(f"/api/v1/tasks/{task['id']}/documents/", {"file": photo()}, format="multipart")
            self.client.post(f"/api/v1/tasks/{task['id']}/submit/", {"report_text": "Tayyor"}, format="json")
        self.assertTrue(Notification.objects.filter(recipient=self.deputy, kind="REPORT_SUBMITTED").exists())

        self.auth(self.deputy)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(f"/api/v1/tasks/{task['id']}/return/", {"reason": "Rasm xira"}, format="json")
        returned = Notification.objects.get(recipient=self.executor, kind="TASK_RETURNED")
        self.assertIn("Rasm xira", returned.body)


class GroupUploadTests(BotTestBase):
    def upload(self, **data):
        payload = {
            "chat_id": self.group.telegram_id,
            "sender_telegram_id": "777",
            "sender_name": "Ali",
            "file": photo(),
        }
        payload.update(data)
        return self.client.post("/api/v1/bot/groups/upload/", payload, format="multipart", **BOT)

    def test_reply_photo_is_attached_to_task(self):
        task = self.create_task_committed(requirement="PHOTO")
        self.accept(task)
        message = TaskGroupMessage.objects.get(task_id=task["id"])
        self.client.force_authenticate(None)

        with self.captureOnCommitCallbacks(execute=True):
            response = self.upload(reply_to_message_id=message.message_id)
        self.assertEqual(response.status_code, 201, response.content)
        body = response.json()
        self.assertEqual(body["task_number"], task["number"])
        self.assertEqual(body["document"]["channel"], "TELEGRAM")
        self.assertEqual(body["document"]["uploaded_by_name"], "Ali")
        self.assertTrue(TelegramGroupMember.objects.filter(group=self.group, telegram_id="777").exists())
        self.assertTrue(Notification.objects.filter(recipient=self.executor, kind="DOCUMENT_ADDED").exists())

    def test_task_number_in_caption(self):
        task = self.create_task_committed(requirement="PHOTO")
        self.accept(task)
        self.client.force_authenticate(None)
        self.assertEqual(self.upload(task_number=f"Rasm {task['number'].lower()}").status_code, 201)

    def test_live_photo_task_rejects_chat_photos(self):
        task = self.create_task_committed(requirement="LIVE_PHOTO")
        self.accept(task)
        message = TaskGroupMessage.objects.get(task_id=task["id"])
        response = self.upload(reply_to_message_id=message.message_id)
        self.assertEqual(response.status_code, 400)
        self.assertIn("jonli foto", response.json()["detail"])

    def test_unknown_message_and_secret(self):
        self.assertEqual(self.upload(reply_to_message_id=999).status_code, 404)
        response = self.client.post("/api/v1/bot/groups/upload/", {}, format="multipart")
        self.assertEqual(response.status_code, 403)


class GroupMemberAccessTests(BotTestBase):
    def setUp(self):
        super().setUp()
        self.colleague = User.objects.create_user(
            username="colleague",
            password="x",
            full_name="Hamkasb",
            role=Role.EXECUTOR,
            direction=self.social,
            telegram_id="888",
        )

    def join(self):
        response = self.client.post(
            "/api/v1/bot/groups/members/",
            {"chat_id": self.group.telegram_id, "telegram_id": "888", "full_name": "Hamkasb"},
            format="json",
            **BOT,
        )
        self.assertEqual(response.status_code, 200, response.content)

    def test_member_sees_and_uploads_but_cannot_accept(self):
        task = self.create_task_committed(requirement="PHOTO")
        self.auth(self.colleague)
        self.assertEqual(self.client.get(f"/api/v1/tasks/{task['id']}/").status_code, 404)

        self.client.force_authenticate(None)
        self.join()
        self.auth(self.colleague)
        self.assertEqual(self.client.get(f"/api/v1/tasks/{task['id']}/").status_code, 200)
        ids = [t["id"] for t in self.client.get("/api/v1/tasks/?scope=group").json()["results"]]
        self.assertEqual(ids, [task["id"]])
        self.assertEqual(self.client.get("/api/v1/tasks/?scope=own").json()["count"], 0)
        self.assertEqual(self.client.post(f"/api/v1/tasks/{task['id']}/accept/").status_code, 403)

        self.accept(task)
        self.auth(self.colleague)
        response = self.client.post(
            f"/api/v1/tasks/{task['id']}/documents/", {"file": photo(), "channel": "TELEGRAM"}, format="multipart"
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["uploaded_by_name"], "Hamkasb")

    def test_left_member_loses_access(self):
        task = self.create_task_committed()
        self.join()
        self.client.post(
            "/api/v1/bot/groups/members/",
            {"chat_id": self.group.telegram_id, "telegram_id": "888", "active": False},
            format="json",
            **BOT,
        )
        self.auth(self.colleague)
        self.assertEqual(self.client.get(f"/api/v1/tasks/{task['id']}/").status_code, 404)


class GroupSyncTests(BotTestBase):
    def sync(self, **data):
        return self.client.post("/api/v1/bot/groups/sync/", data, format="json", **BOT)

    def test_bot_added_and_removed(self):
        response = self.sync(chat_id="-100500", title="Navbahor MFY", event="joined")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "PENDING")
        self.assertEqual(self.sync(chat_id="-100500", title="", event="left").json()["status"], "DISABLED")
        self.assertEqual(self.sync(chat_id="-100500", title="Yangi nom", event="joined").json()["name"], "Yangi nom")

    def test_requires_secret(self):
        response = self.client.post("/api/v1/bot/groups/sync/", {"chat_id": "1", "event": "joined"}, format="json")
        self.assertEqual(response.status_code, 403)


class NotificationApiTests(BotTestBase):
    def test_list_read_and_count(self):
        self.create_task_committed()
        self.create_task_committed()
        self.auth(self.executor)
        self.assertEqual(self.client.get("/api/v1/notifications/unread-count/").json(), {"unread": 2})
        items = self.client.get("/api/v1/notifications/").json()["results"]
        self.assertEqual(len(items), 2)
        self.assertTrue(self.client.post(f"/api/v1/notifications/{items[0]['id']}/read/").json()["is_read"])
        self.assertEqual(len(self.client.get("/api/v1/notifications/?unread=true").json()["results"]), 1)
        self.client.post("/api/v1/notifications/read-all/")
        self.assertEqual(self.client.get("/api/v1/notifications/unread-count/").json(), {"unread": 0})

        self.auth(self.deputy)
        self.assertEqual(self.client.get(f"/api/v1/notifications/{items[0]['id']}/").status_code, 404)

    def test_bot_user_summary(self):
        self.create_task_committed()
        self.client.force_authenticate(None)
        self.assertFalse(self.client.get("/api/v1/bot/users/555/", **BOT).json()["linked"])
        self.executor.telegram_id = "555"
        self.executor.save()
        body = self.client.get("/api/v1/bot/users/555/", **BOT).json()
        self.assertTrue(body["linked"])
        self.assertEqual(len(body["tasks"]), 1)
        self.assertEqual(body["unread_notifications"], 1)


class BotCreateTaskTests(APITestBase):
    def setUp(self):
        for user, telegram_id in ((self.admin, "900"), (self.deputy, "901"), (self.executor, "902")):
            User.objects.filter(pk=user.pk).update(telegram_id=telegram_id)

    def options(self, telegram_id):
        return self.client.get(f"/api/v1/bot/users/{telegram_id}/task-options/", **BOT)

    def create(self, telegram_id, **overrides):
        body = {
            "telegram_id": telegram_id,
            "title": "Botdan topshiriq",
            "description": "Matn",
            "direction": str(self.finance.pk),
            "executor": str(self.executor.pk),
            "group": str(self.group.pk),
            "due_at": (timezone.now() + timedelta(days=2)).isoformat(),
            "requirement": "PHOTO",
            **overrides,
        }
        return self.client.post("/api/v1/bot/tasks/", body, format="json", **BOT)

    def test_needs_bot_secret(self):
        self.assertIn(self.client.get("/api/v1/bot/users/900/task-options/").status_code, (401, 403))
        self.assertIn(self.client.post("/api/v1/bot/tasks/", {}, format="json").status_code, (401, 403))

    def test_options_follow_permissions(self):
        names = {row["name"] for row in self.options("900").json()["directions"]}
        self.assertEqual(names, {"Moliya", "Ijtimoiy soha"})
        rows = self.options("901").json()["directions"]
        self.assertEqual([row["name"] for row in rows], ["Moliya"])
        self.assertEqual([row["id"] for row in rows[0]["executors"]], [str(self.executor.pk)])
        self.assertEqual([row["id"] for row in rows[0]["groups"]], [str(self.group.pk)])
        self.assertEqual(self.options("902").status_code, 403)
        self.assertEqual(self.options("999").status_code, 403)

    def test_profile_reports_the_permission(self):
        for telegram_id, expected in (("900", True), ("902", False), ("999", False)):
            body = self.client.get(f"/api/v1/bot/users/{telegram_id}/", **BOT).json()
            self.assertIs(body["can_create_task"], expected)

    def test_create(self):
        response = self.create("900")
        self.assertEqual(response.status_code, 201, response.content)
        task = Task.objects.get(pk=response.json()["id"])
        self.assertEqual((task.creator_id, task.is_mayor_task), (self.admin.pk, False))
        self.assertTrue(task.audit_entries.filter(channel="TELEGRAM", action="Topshiriq yaratildi").exists())

    def test_create_respects_permissions(self):
        self.assertEqual(self.create("902").status_code, 403)
        social = {"direction": str(self.social.pk), "executor": str(self.other_executor.pk), "group": None}
        self.assertEqual(self.create("901", **social).status_code, 403)
        User.objects.filter(pk=self.executor.pk).update(extra_permissions=["CREATE_TASK"])
        self.assertEqual(self.create("902").status_code, 201)
