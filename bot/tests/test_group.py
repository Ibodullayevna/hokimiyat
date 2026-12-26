"""Report files, buttons and texts in a group, driven through the real dispatcher."""

import io
import unittest
from datetime import UTC, datetime
from unittest import mock

from aiogram import Bot, Dispatcher
from aiogram.types import CallbackQuery, Chat, Document, Message, PhotoSize, Update, User

from app import ui
from app.api import ApiError
from app.config import Config
from app.handlers import create_task, group, private

from .test_create_task import FakeSession

TASK_ID = "5016641f-444b-4f27-b5fa-31059ad95117"
CHAT = Chat(id=-1001, type="supergroup", title="Guruh")
USER = User(id=7, is_bot=False, first_name="Ali")
BOT_USER = User(id=1, is_bot=True, first_name="Bot")
CONFIG = Config("1:a", "s", "http://x", "https://h.example/tg", "app", 60)


class FakeApi:
    def __init__(self):
        self.calls = []
        self.tasks = [{"id": TASK_ID, "number": "T-00001", "title": "Hashar", "review_mode": "AI"}]
        self.error = None
        self.results = {}

    def __getattr__(self, name):
        async def call(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            if self.error and name != "sync_member":
                raise self.error
            if name in self.results:
                return self.results[name]
            if name == "open_tasks":
                return self.tasks
            result = {"task_id": TASK_ID, "task_number": "T-00001", "needs_submit": True, "files": 1}
            return {"number": "T-00001"} if name == "submit_report" else result

        return call

    def named(self, name):
        return [call for call in self.calls if call[0] == name]


class GroupReportTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        for router in (private.router, create_task.router, group.router):
            router._parent_router = None
        self.session = FakeSession()
        self.bot = Bot("1:a", session=self.session)
        self.api = FakeApi()
        self.dp = Dispatcher(api=self.api, config=CONFIG)
        self.dp.include_routers(private.router, create_task.router, group.router)
        group._album_files.clear()
        group._link_prompts.clear()
        self.next_id = 10
        for patcher in (
            mock.patch.object(group, "ALBUM_WAIT", 0.05),
            mock.patch.object(Bot, "download", mock.AsyncMock(side_effect=lambda item: io.BytesIO(b"data"))),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    def message(self, **kwargs):
        self.next_id += 1
        return Message(message_id=self.next_id, date=datetime.now(UTC), chat=CHAT, from_user=USER, **kwargs)

    def post(self):
        return Message(message_id=5, date=datetime.now(UTC), chat=CHAT, from_user=BOT_USER, text="T-00001")

    async def feed(self, message=None, **kwargs):
        await self.dp.feed_update(self.bot, Update(update_id=self.next_id, message=message, **kwargs))

    async def press(self, data):
        callback = CallbackQuery(id="1", from_user=USER, chat_instance="x", data=data, message=self.post())
        await self.feed(callback_query=callback)

    def replies(self):
        return [m for m in self.session.sent if m.__api_method__ == "sendMessage"]

    @staticmethod
    def photo():
        return [PhotoSize(file_id="f", file_unique_id="u", width=1, height=1)]

    async def test_photo_reply_is_attached_with_submit_button(self):
        await self.feed(self.message(photo=self.photo(), reply_to_message=self.post()))
        [(_, _, sent)] = self.api.named("upload_to_task")
        self.assertEqual((sent["reply_to_message_id"], sent["message"]["message_id"]), (5, 11))
        [reply] = self.replies()
        button = reply.reply_markup.inline_keyboard[0][0]
        self.assertEqual((button.text, button.callback_data), (ui.BTN_SUBMIT, f"rep:{TASK_ID}"))

    async def test_album_gets_one_answer(self):
        import asyncio

        messages = [
            self.message(photo=self.photo(), media_group_id="a", reply_to_message=self.post()) for _ in range(3)
        ]
        await asyncio.gather(*(self.feed(message) for message in messages))
        self.assertEqual(len(self.api.named("upload_to_task")), 3)
        [reply] = self.replies()
        self.assertIn("3 ta fayl", reply.text)

    async def test_unlinked_photo_asks_for_the_task(self):
        await self.feed(self.message(photo=self.photo()))
        self.assertEqual(len(self.api.named("send_to_inbox")), 1)
        self.assertEqual(self.api.named("upload_to_task"), [])
        data = self.replies()[0].reply_markup.inline_keyboard[0][0].callback_data
        self.assertLessEqual(len(data.encode()), 64)
        await self.press(data)
        self.assertEqual(self.api.named("link_files")[0][1], (CHAT.id, 11, USER.id, TASK_ID))

    async def test_ordinary_photo_is_ignored_without_open_reports(self):
        self.api.tasks = []
        await self.feed(self.message(photo=self.photo()))
        self.assertEqual((self.api.named("send_to_inbox"), self.replies()), ([], []))
        document = Document(file_id="d", file_unique_id="d", file_name="a.pdf", mime_type="application/pdf")
        await self.feed(self.message(document=document))
        self.assertEqual(len(self.api.named("send_to_inbox")), 1)

    async def test_submit_button(self):
        await self.press(f"rep:{TASK_ID}")
        self.assertEqual(self.api.named("submit_report")[0][1], (CHAT.id, USER.id, "Ali", TASK_ID))
        self.assertIn("tekshirishga yuborildi", self.replies()[0].text)
        self.api.error = ApiError(403, "Mumkin emas")
        await self.press(f"rep:{TASK_ID}")
        self.assertEqual(self.session.sent[-1].text, "Mumkin emas")
        self.assertEqual(len(self.replies()), 1)

    async def test_text_reply(self):
        await self.feed(self.message(text="Xo'p", reply_to_message=self.post()))
        await self.feed(self.message(text="Hashar o'tkazildi, 40 kishi qatnashdi", reply_to_message=self.post()))
        self.assertEqual(len(self.api.named("group_text")), 1)

    async def test_monitored_group_sends_files_to_the_queue(self):
        self.api.results = {"route": {"mode": "intake"}, "intake": {"intake": 3}}
        await self.feed(self.message(photo=self.photo(), media_group_id="a", caption="Ish bajarildi"))
        await self.feed(self.message(photo=self.photo(), media_group_id="a", reply_to_message=self.post()))
        first, second = (call[2] for call in self.api.named("intake"))
        self.assertEqual((first["sender_id"], first["message"]["media_group_id"]), (USER.id, "a"))
        self.assertEqual((first["reply_to_message_id"], second["reply_to_message_id"]), (None, 5))
        self.assertEqual(self.replies(), [], "the backend answers when the album is sorted")
        self.assertEqual(self.api.named("upload_to_task"), [])
        self.assertEqual([m.__api_method__ for m in self.session.sent], ["setMessageReaction"] * 2)

    async def test_unknown_sender_is_asked_to_link_once(self):
        self.api.results = {"route": {"mode": "link"}}
        with mock.patch.object(Bot, "me", mock.AsyncMock(return_value=mock.Mock(username="hokim_bot"))):
            await self.feed(self.message(photo=self.photo()))
            await self.feed(self.message(photo=self.photo()))
        [reply] = self.replies()
        self.assertEqual(reply.reply_markup.inline_keyboard[0][0].url, "https://t.me/hokim_bot?start=link")
        self.assertEqual(self.api.named("intake"), [])

    async def test_task_choice(self):
        self.api.results = {"confirm": {"text": "✅ Qabul qilindi", "submit_task": TASK_ID}}
        await self.press("mon:p:12:45")
        self.assertEqual(self.api.named("confirm")[0][1], (CHAT.id, USER.id, "p", 12, 45))
        [edit] = [m for m in self.session.sent if m.__api_method__ == "editMessageText"]
        self.assertEqual(edit.reply_markup.inline_keyboard[0][0].callback_data, f"rep:{TASK_ID}")
        self.api.error = ApiError(403, "Faylni yuborgan rais tanlaydi")
        await self.press("mon:i:12:45")
        self.assertEqual(self.session.sent[-1].text, "Faylni yuborgan rais tanlaydi")
        await self.press("mon:i:x")
        self.assertEqual(self.session.sent[-1].text, "Xabar eskirgan.")

    async def test_rating_command(self):
        self.api.results = {"rating": {"monitored": True, "messages": ["bir", "ikki"]}}
        await self.feed(self.message(text="/reyting"))
        self.assertEqual([m.text for m in self.replies()], ["bir", "ikki"])
        self.api.results = {"rating": {"monitored": False, "messages": []}}
        await self.feed(self.message(text="/reyting"))
        self.assertIn("yoqilmagan", self.replies()[-1].text)


if __name__ == "__main__":
    unittest.main()
