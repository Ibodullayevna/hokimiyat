"""Drives the real dispatcher with fake Telegram updates."""

import unittest
from datetime import UTC, datetime, timedelta
from unittest import mock

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.types import CallbackQuery, Chat, Message, Update, User

from app import ui
from app.api import ApiError
from app.config import Config
from app.handlers import create_task, private

USER = User(id=7, is_bot=False, first_name="Admin")
CHAT = Chat(id=7, type="private")
CONFIG = Config("1:a", "s", "http://x", "https://h.example/tg", "app", 60)


class FakeSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.sent = []

    async def make_request(self, bot, method, timeout=None):
        self.sent.append(method)
        if method.__api_method__ in {"sendMessage", "editMessageText", "editMessageReplyMarkup"}:
            return Message(message_id=len(self.sent), date=datetime.now(UTC), chat=CHAT, text="x").as_(bot)
        return True

    async def close(self):
        pass

    async def stream_content(self, *args, **kwargs):
        yield b""


class FakeApi:
    def __init__(self):
        self.created = []
        self.fail_next = False

    async def user(self, telegram_id):
        return {"linked": True, "full_name": "A", "role": "R", "can_create_task": True, "tasks": []}

    async def task_options(self, telegram_id):
        return {
            "directions": [
                {
                    "id": "d1",
                    "name": "Moliya",
                    "executors": [{"id": f"e{i}", "name": f"Xodim {i}"} for i in range(10)],
                    "groups": [{"id": "g1", "name": "Guruh"}],
                },
                {"id": "d2", "name": "Bo'sh", "executors": [], "groups": []},
            ],
            "requirements": [{"value": "DOCUMENT", "label": "Hujjat"}, {"value": "PHOTO", "label": "Foto"}],
        }

    async def create_task(self, **payload):
        if self.fail_next:
            self.fail_next = False
            raise ApiError(503, "Aloqa yo'q")
        self.created.append(payload)
        return {"id": "t1", "number": "T-00001"}


class CreateTaskDialogueTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.session = FakeSession()
        self.bot = Bot("1:a", session=self.session, default=DefaultBotProperties(parse_mode="HTML"))
        self.api = FakeApi()
        self.dp = Dispatcher(api=self.api, config=CONFIG)
        self.dp.include_routers(private.router, create_task.router)
        self.updates = 0

    async def asyncTearDown(self):
        # Routers are module-level and may belong to one dispatcher at a time.
        for router in (private.router, create_task.router):
            router._parent_router = None

    async def _feed(self, **event):
        self.updates += 1
        self.session.sent.clear()
        await self.dp.feed_update(self.bot, Update(update_id=self.updates, **event))
        return [getattr(m, "text", None) for m in self.session.sent if getattr(m, "text", None)]

    async def say(self, text):
        message = Message(message_id=1, date=datetime.now(UTC), chat=CHAT, from_user=USER, text=text)
        return await self._feed(message=message)

    async def press(self, data):
        message = Message(message_id=1, date=datetime.now(UTC), chat=CHAT, text="x")
        query = CallbackQuery(id="1", from_user=USER, chat_instance="1", message=message, data=data)
        return await self._feed(callback_query=query)

    async def fill(self):
        await self.say(ui.BTN_NEW_TASK)
        for data in ("dir:0", "page:exec:1", "exec:9", "group:0"):
            await self.press(data)
        await self.say("Yangi hisobot")
        await self.say("To'liq matn")
        await self.press("req:1")
        return await self.press("due:3")

    async def test_whole_dialogue(self):
        summary = await self.fill()
        for part in ("Yangi hisobot", "Xodim 9", "Guruh", "Foto"):
            self.assertIn(part, summary[-1])
        self.assertIn("T-00001", (await self.press(ui.CB_CONFIRM))[-1])
        await self.press(ui.CB_CONFIRM)  # a second tap does nothing
        self.assertEqual(len(self.api.created), 1)
        payload = self.api.created[0]
        self.assertEqual(
            (payload["telegram_id"], payload["executor"], payload["group"], payload["requirement"]),
            ("7", "e9", "g1", "PHOTO"),
        )
        self.assertGreater(datetime.fromisoformat(payload["due_at"]), datetime.now(UTC))

    async def test_failed_request_can_be_retried(self):
        await self.fill()
        self.api.fail_next = True
        self.assertIn("Aloqa yo'q", (await self.press(ui.CB_CONFIRM))[-1])
        await self.press(ui.CB_CONFIRM)
        self.assertEqual(len(self.api.created), 1)

    async def test_menu_button_leaves_the_dialogue(self):
        await self.say("/new")
        for data in ("dir:0", "exec:0", "group:skip"):
            await self.press(data)
        self.assertIn("faol topshiriqlar yo'q", (await self.say(ui.BTN_TASKS))[-1])
        self.assertEqual(await self.say("Bu endi nom emas"), [])

    async def test_no_permission(self):
        with mock.patch.object(
            self.api, "task_options", side_effect=ApiError(403, "Topshiriq yaratishga ruxsat yo'q.")
        ):
            self.assertIn("ruxsat yo'q", (await self.say(ui.BTN_NEW_TASK))[-1])


class DueDateTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(ui.parse_due(" 25.01.2027  09:30 ").isoformat(), "2027-01-25T09:30:00+05:00")
        self.assertEqual(ui.parse_due("25.01.2027").isoformat(), "2027-01-25T18:00:00+05:00")
        self.assertIsNone(ui.parse_due("ertaga"))

    def test_quick_due_uses_tashkent_days(self):
        late = datetime(2027, 1, 1, 20, 0, tzinfo=UTC)  # already 2 January in Tashkent
        self.assertEqual(ui.quick_due(1, late).isoformat(), "2027-01-03T18:00:00+05:00")
        self.assertEqual(ui.quick_due(1, late).utcoffset(), timedelta(hours=5))

    def test_menu_shows_the_button_only_with_permission(self):
        texts = [b.text for row in ui.main_menu({"can_create_task": True}).keyboard for b in row]
        self.assertIn(ui.BTN_NEW_TASK, texts)
        texts = [b.text for row in ui.main_menu({}).keyboard for b in row]
        self.assertNotIn(ui.BTN_NEW_TASK, texts)
