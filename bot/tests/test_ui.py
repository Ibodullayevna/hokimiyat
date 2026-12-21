import unittest

from app import ui
from app.api import error_message
from app.config import Config

CONFIG = Config(
    token="t",
    bot_secret="s",
    backend_url="http://b/api/v1",
    webapp_url="https://h.uz/tg",
    miniapp_short_name="app",
    member_cache_seconds=60,
)
TASK_ID = "0b0f5d2e-4f6a-4a3e-9d55-0d8a0a6c1f11"


class UiTests(unittest.TestCase):
    def test_start_payload(self):
        self.assertEqual(ui.parse_start_payload(f"task_{TASK_ID}"), TASK_ID)
        self.assertIsNone(ui.parse_start_payload("task_../../etc"))
        self.assertIsNone(ui.parse_start_payload(None))

    def test_task_number(self):
        self.assertEqual(ui.find_task_number("rasm t-00012 uchun"), "T-00012")
        self.assertEqual(ui.find_task_number("rasm"), "")
        self.assertEqual(ui.find_task_number(None), "")

    def test_app_urls(self):
        self.assertEqual(ui.app_url(CONFIG, f"tasks/{TASK_ID}"), f"https://h.uz/tg/tasks/{TASK_ID}")
        http = Config(**{**CONFIG.__dict__, "webapp_url": "http://localhost/tg"})
        self.assertIsNone(ui.app_button(http, "x"))
        self.assertIsNone(ui.inline([None]))

    def test_tasks_text_and_keyboard(self):
        user = {
            "full_name": "Ali",
            "role": "Ijrochi",
            "unread_notifications": 1,
            "tasks": [
                {
                    "id": TASK_ID,
                    "number": "T-00001",
                    "title": "Yo'l <ta'miri>",
                    "status": "NEW",
                    "status_label": "Yangi",
                    "due_at": "2026-12-25T13:00:00+05:00",
                    "is_overdue": True,
                }
            ],
        }
        text = ui.tasks_text(user)
        self.assertIn("&lt;ta'miri&gt;", text)
        self.assertIn("25.12.2026 13:00", text)
        self.assertIn("muddati o'tgan", text)
        keyboard = ui.tasks_keyboard(CONFIG, user)
        self.assertEqual(keyboard.inline_keyboard[0][0].web_app.url, f"https://h.uz/tg/tasks/{TASK_ID}")
        self.assertEqual(ui.tasks_text({"tasks": []}), "Sizda faol topshiriqlar yo'q. 🎉")

    def test_error_message(self):
        self.assertEqual(error_message({"detail": "Topilmadi"}), "Topilmadi")
        self.assertEqual(error_message({"phone": ["Noto'g'ri raqam"]}), "Noto'g'ri raqam")
        self.assertEqual(error_message(["A"]), "A")


if __name__ == "__main__":
    unittest.main()
