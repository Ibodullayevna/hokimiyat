"""Group monitoring from the Telegram message to the percent, the PDF and the rating (mock AI provider)."""

import io
import re
import shutil
from datetime import timedelta
from decimal import Decimal
from unittest import mock, skipUnless

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfReader

from apps.accounts.models import User
from apps.ai import pipeline
from apps.ai.models import AICall, AISettings
from apps.ai.providers.base import AIResponse, ProviderUnavailable
from apps.ai.testing import FakeProvider, picture
from apps.ai.tests import docx
from apps.audit.models import AuditEntry
from apps.bot.models import TaskGroupMessage, TelegramDelivery
from apps.bot.tests import BOT, TELEGRAM, FakeTelegram
from apps.core.models import PlatformSettings
from apps.core.permissions import Role
from apps.core.testing import APITestBase
from apps.organization.models import Mahalla, TelegramGroup
from apps.tasks import review
from apps.tasks.models import InboxDocument, Task, TaskBatch, TaskDocument

from . import intake, jobs, progress, rating
from .models import Intake, Portfolio, Protocol

PROTOCOL = "BAYONNOMA №7\n12.12.2026\nNavbahor mahallasi yig'ilishi. Qatnashchilar: 25 nafar."


class MonitoringAI(FakeProvider):
    """Also answers the two monitoring prompts, with what a test has put into ``intake`` and ``protocol``."""

    def __init__(self):
        super().__init__()
        self.intake: dict = {}
        self.kinds: list[str] = []
        self.protocol: dict = {}

    def generate(self, request):
        if request.schema_name == "group_files":
            self.requests.append(request)
            if self.error:
                raise self.error
            ids = re.findall(r'<file id="(F\d+)"', self.text())
            kinds = self.kinds or ["work"] * len(ids)
            data = {
                "task_id": "",
                "confidence": 95,
                "is_valid_evidence": True,
                "qty_visible": False,
                "estimated_qty": 0,
                "reason": "Ish ko'rinib turibdi",
                "files": [
                    {
                        "file_id": file_id,
                        "kind": kind,
                        "is_valid_evidence": kind in {"work", "document"},
                        "reason": "Ekran surati" if kind == "screenshot" else "",
                    }
                    for file_id, kind in zip(ids, kinds, strict=True)
                ],
                **self.intake,
            }
            return AIResponse(data, input_tokens=500, output_tokens=100)
        if request.schema_name == "protocol":
            self.requests.append(request)
            if self.error:
                raise self.error
            data = {
                "is_protocol": True,
                "number": "7",
                "date": "12.12.2026",
                "unit_name": "Navbahor",
                "unit_matches": "yes",
                "summary": "Ko'chat ekish masalasi ko'rildi.",
                "items": [],
                **self.protocol,
            }
            return AIResponse(data, input_tokens=500, output_tokens=100)
        return super().generate(request)


@override_settings(**TELEGRAM, AI_PROVIDER="openai", AI_MODEL="", AI_REVIEW_MODEL="", AI_FALLBACK_MODEL="")
class MonitoringTestBase(APITestBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.group.monitoring = True
        cls.group.save()
        cls.reviewer = User.objects.create_user(
            username="reviewer", full_name="Reviewer", role=Role.REVIEWER, direction=cls.finance
        )
        cls.heads, cls.places = [], []
        for number, name in enumerate(["Bahor", "Guliston", "Tinchlik"], start=1):
            head = User.objects.create_user(
                username=f"rais{number}", full_name=f"{name} raisi", role=Role.MAHALLA_HEAD, telegram_id=f"90{number}"
            )
            place = Mahalla.objects.create(name=name, manager=head)
            place.directions.add(cls.finance)
            cls.heads.append(head)
            cls.places.append(place)
        cls.head, cls.place = cls.heads[0], cls.places[0]

    def setUp(self):
        super().setUp()
        config = AISettings.load()
        config.enabled = config.external_processing_allowed = True
        config.auto_submit_minutes = 0
        config.save()
        self.ai = MonitoringAI()
        self.telegram = FakeTelegram()
        self.sent_files = []

        def send_document(chat_id, name, content, payload):
            self.sent_files.append((chat_id, name, content))
            return {"message_id": 5000 + len(self.sent_files)}

        for patcher in (
            mock.patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"}),
            mock.patch("apps.ai.providers.get_provider", lambda code: self.ai),
            mock.patch("apps.bot.telegram_api.call", self.telegram),
            mock.patch("apps.bot.telegram_api.send_document", send_document),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        self.message_id = 1000

    # -- helpers --
    def ai_off(self):
        config = AISettings.load()
        config.enabled = False
        config.save()

    def batch(self, title="Ko'chat ekish", **extra) -> list[Task]:
        self.auth(self.deputy)
        body = {
            "title": title,
            "description": "Har mahallada ko'chat ekilsin",
            "direction": str(self.finance.pk),
            "group": str(self.group.pk),
            "mahallas": [str(place.pk) for place in self.places],
            "due_at": (timezone.now() + timedelta(days=3)).isoformat(),
            "requirement": "PHOTO",
            "review_mode": "AI",
            **extra,
        }
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post("/api/v1/batches/", body, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        self.client.force_authenticate(None)
        return list(Task.objects.filter(batch=response.json()["id"]).order_by("sequence"))

    def send(self, *files, sender="901", album="", message_id=None, expect=202, **extra):
        """Every file is one Telegram message."""
        for file in files:
            self.message_id += 1
            body = {
                "chat_id": self.group.telegram_id,
                "message_id": message_id or self.message_id,
                "sender_telegram_id": sender,
                "sender_name": "Rais",
                "media_group_id": album,
                "file": file,
                **extra,
            }
            response = self.client.post("/api/v1/bot/groups/intake/", body, format="multipart", **BOT)
            self.assertEqual(response.status_code, expect, response.content)
        return Intake.objects.order_by("-pk").first()

    def work(self):
        """Run the worker until its queues are empty."""
        Intake.objects.filter(status="QUEUED").update(run_after=timezone.now())
        with self.captureOnCommitCallbacks(execute=True):
            while jobs.process_next():
                pass

    def confirm(self, intake, sequence, sender="901", kind="i"):
        body = {
            "chat_id": self.group.telegram_id,
            "telegram_id": sender,
            "kind": kind,
            "intake": intake.pk,
            "task": sequence,
        }
        return self.client.post("/api/v1/bot/groups/confirm/", body, format="json", **BOT)

    def replies(self):
        return self.telegram.to(self.group.telegram_id)

    def buttons(self):
        rows = self.replies()[-1].get("reply_markup", {}).get("inline_keyboard", [])
        return [button["callback_data"] for row in rows for button in row if "callback_data" in button]

    def fresh(self, task) -> Task:
        return Task.objects.get(pk=task.pk)


def photo(seed, name="foto.jpg", **kwargs):
    return SimpleUploadedFile(name, picture(seed, **kwargs), content_type="image/jpeg")


class IntakeTests(MonitoringTestBase):
    def test_one_post_for_all_mahallas(self):
        tasks = self.batch()
        [post] = self.replies()
        self.assertIn("umumiy topshiriq", post["text"])
        self.assertIn("3 ta mahalla", post["text"])
        self.assertEqual(TaskGroupMessage.objects.get().batch, tasks[0].batch)

    def test_photo_goes_to_the_senders_own_task(self):
        tasks = self.batch(target_qty="40", unit="dona")
        self.ai.intake = {"task_id": tasks[1].number, "qty_visible": True, "estimated_qty": 12}
        self.send(photo(1), photo(2), sender="902", album="A1")
        self.work()
        self.assertEqual(AICall.objects.count(), 1, "one paid call per album")
        task = self.fresh(tasks[1])
        self.assertEqual((task.status, task.documents.count()), ("IN_PROGRESS", 2))
        self.assertEqual(task.estimated_qty, Decimal("12"))
        self.assertEqual(progress.percent(task), 30)
        text = self.replies()[-1]["text"]
        self.assertIn("30%", text)
        self.assertIn("AI dastlabki bahosi", text)
        self.assertEqual(self.buttons(), [f"rep:{task.pk}"])
        # The model sees only this mahalla's tasks.
        self.assertIn(tasks[1].number, self.ai.text())
        self.assertNotIn(tasks[0].number, self.ai.text())

    def test_repeated_request_and_worker_change_nothing(self):
        tasks = self.batch()
        self.ai.intake = {"task_id": tasks[0].number}
        self.send(photo(1), message_id=77)
        self.send(photo(1), message_id=77)
        self.assertEqual((Intake.objects.count(), InboxDocument.objects.count()), (1, 1))
        self.work()
        self.work()
        self.send(photo(1), message_id=77)
        self.work()
        self.assertEqual(self.fresh(tasks[0]).documents.count(), 1)
        self.assertEqual(AICall.objects.count(), 1)

    def test_request_that_waited_for_the_row_stores_nothing(self):
        """Two parallel copies of one message: the second looks again after it gets the lock."""
        self.batch()
        self.send(photo(1), message_id=77, album="A")
        Intake.objects.update(status="RUNNING")
        real, answers = intake._received, [None]
        with mock.patch(
            "apps.monitoring.intake._received", side_effect=lambda data: answers.pop() if answers else real(data)
        ):
            self.send(photo(1), message_id=77, album="A")
        self.assertEqual((Intake.objects.count(), InboxDocument.objects.count()), (1, 1))

    def test_crash_after_the_paid_answer_does_not_pay_twice(self):
        tasks = self.batch()
        self.ai.intake = {"task_id": tasks[0].number, "qty_visible": True, "estimated_qty": 5}
        self.send(photo(1))
        with mock.patch("apps.monitoring.intake.attach", side_effect=RuntimeError("uzildi")):
            self.work()
        intake = Intake.objects.get()
        self.assertEqual((intake.status, intake.attempts), ("QUEUED", 1))
        self.work()
        intake.refresh_from_db()
        self.assertEqual(intake.status, "DONE")
        self.assertEqual(self.fresh(tasks[0]).estimated_qty, Decimal("5"))
        self.assertEqual(AICall.objects.count(), 1)

    def test_crashed_worker_row_is_taken_again(self):
        self.batch()
        self.send(photo(1))
        Intake.objects.update(run_after=timezone.now())
        self.assertIsNotNone(Intake.claim())
        self.assertIsNone(Intake.claim(), "a claimed row is not given to a second worker")
        Intake.objects.update(locked_at=timezone.now() - timedelta(hours=1))
        self.assertIsNotNone(Intake.claim())

    def test_low_confidence_is_confirmed_with_buttons(self):
        tasks = self.batch() + self.batch(title="Ko'cha tozalash")
        self.ai.intake = {"task_id": tasks[0].number, "confidence": 40}
        self.send(photo(1))
        self.work()
        intake = Intake.objects.get()
        self.assertEqual(intake.status, "CONFIRM")
        self.assertEqual(
            self.buttons(),
            [
                f"mon:i:{intake.pk}:{tasks[0].sequence}",
                f"mon:i:{intake.pk}:{tasks[3].sequence}",
                f"mon:i:{intake.pk}:0",
            ],
        )
        self.assertEqual(self.confirm(intake, tasks[3].sequence, sender="902").status_code, 403)
        self.assertEqual(self.confirm(intake, tasks[1].sequence).status_code, 400, "another mahalla's task")
        response = self.confirm(intake, tasks[3].sequence)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["submit_task"], str(tasks[3].pk))
        self.assertEqual(self.fresh(tasks[3]).documents.count(), 1)
        self.assertEqual(self.confirm(intake, tasks[0].sequence).status_code, 409)

    def test_none_of_them(self):
        self.batch()
        self.ai.intake = {"confidence": 10}
        self.send(photo(1))
        self.work()
        intake = Intake.objects.get()
        self.assertEqual(self.confirm(intake, 0).status_code, 200)
        self.assertEqual(TaskDocument.objects.count(), 0)
        self.assertTrue(InboxDocument.objects.filter(attached_task=None).exists(), "the file is kept for the staff")

    def test_reply_is_a_hint_and_a_conflict_is_asked(self):
        first, second = self.batch(), self.batch(title="Ko'cha tozalash")
        post = TaskGroupMessage.objects.get(batch=first[0].batch).message_id
        self.ai.intake = {"confidence": 30}
        self.send(photo(1), reply_to_message_id=post)
        self.work()
        self.assertEqual(self.fresh(first[0]).documents.count(), 1, "unsure AI: the answered post decides")
        self.ai.intake = {"task_id": second[0].number, "confidence": 97}
        self.send(photo(2), reply_to_message_id=post)
        self.work()
        self.assertEqual(Intake.objects.order_by("-pk").first().status, "CONFIRM")

    def test_screenshot_is_refused_and_the_rest_is_taken(self):
        tasks = self.batch()
        self.ai.intake = {"task_id": tasks[0].number}
        self.ai.kinds = ["work", "screenshot"]
        self.send(photo(1), photo(2), album="B")
        self.work()
        self.assertEqual(self.fresh(tasks[0]).documents.count(), 1)
        self.assertIn("Ekran surati", self.replies()[-1]["text"])
        self.ai.kinds = ["meme"]
        self.ai.intake |= {"reason": "Bu hazil rasm"}
        self.send(photo(3))
        self.work()
        self.assertIn("Bu hazil rasm", self.replies()[-1]["text"])
        self.assertEqual(Intake.objects.order_by("-pk").first().status, "REJECTED")

    def test_repeated_photo_is_blocked_before_the_ai(self):
        tasks = self.batch()
        self.ai.intake = {"task_id": tasks[0].number}
        self.send(photo(1))
        self.work()
        self.send(photo(1, size=(320, 240), quality=60))  # the same picture, resized and recompressed
        self.work()
        self.assertIn("avval yuborilgan", self.replies()[-1]["text"])
        self.send(photo(1), sender="902")
        self.work()
        self.assertIn("boshqa mahalladan", self.replies()[-1]["text"])
        self.assertEqual(AICall.objects.count(), 1)
        self.assertEqual(TaskDocument.objects.count(), 1)

    def test_same_photo_twice_in_one_album(self):
        tasks = self.batch()
        self.ai.intake = {"task_id": tasks[0].number}
        self.send(photo(1), photo(1), photo(2), album="C")
        self.work()
        self.assertEqual(self.fresh(tasks[0]).documents.count(), 2)

    def test_without_ai_the_sender_chooses(self):
        self.ai_off()
        tasks = self.batch()
        self.send(photo(1))
        self.work()
        self.assertEqual(self.ai.requests, [])
        self.assertEqual(Intake.objects.get().status, "CONFIRM")
        post = TaskGroupMessage.objects.get(batch=tasks[0].batch).message_id
        self.send(photo(2), reply_to_message_id=post)
        self.work()
        self.assertEqual(self.fresh(tasks[0]).documents.count(), 1)
        self.assertIsNone(self.fresh(tasks[0]).estimated_qty)

    def test_confidential_task_never_reaches_the_ai(self):
        self.batch(is_confidential=True)
        self.send(photo(1))
        self.work()
        self.assertEqual(self.ai.requests, [])
        self.assertEqual(Intake.objects.get().status, "CONFIRM")

    def test_ai_outage_is_retried_then_asked(self):
        self.batch()
        self.ai.error = ProviderUnavailable("vaqtincha")
        self.send(photo(1))
        for _ in range(4):
            self.work()
        self.assertEqual(len(self.ai.requests), 4)
        self.assertEqual(Intake.objects.get().status, "CONFIRM")

    def test_route(self):
        self.batch()

        def mode(telegram_id, chat="-1001", **extra):
            body = {"chat_id": chat, "telegram_id": telegram_id, **extra}
            return self.client.post("/api/v1/bot/groups/route/", body, format="json", **BOT).json()["mode"]

        self.assertEqual(mode("901"), "intake")
        self.assertEqual(mode("12345"), "link")
        self.assertEqual(mode("12345", has_hint=True), "legacy")
        self.assertEqual(mode("901", chat="-55"), "legacy")
        TelegramGroup.objects.update(monitoring=False)
        self.assertEqual(mode("901"), "legacy")

    def test_text_reply_to_the_common_post_is_the_senders_own(self):
        tasks = self.batch(requirement="TEXT_ONLY")
        post = TaskGroupMessage.objects.get().message_id
        body = {"chat_id": "-1001", "message_id": 5, "reply_to_message_id": post, "text": "40 ta ko'chat ekildi"}

        def reply(sender, number):
            data = {**body, "message_id": number, "sender_telegram_id": sender}
            return self.client.post("/api/v1/bot/groups/text/", data, format="json", **BOT)

        self.assertEqual(reply("903", 5).json()["task_number"], tasks[2].number)
        self.assertEqual(reply("555", 6).status_code, 403)

    def test_another_mahalla_cannot_press_submit(self):
        tasks = self.batch()
        self.ai.intake = {"task_id": tasks[0].number}
        self.send(photo(1))
        self.work()
        body = {"chat_id": "-1001", "telegram_id": "902", "task": str(tasks[0].pk)}
        self.assertEqual(self.client.post("/api/v1/bot/groups/submit/", body, format="json", **BOT).status_code, 403)


class ProtocolTests(MonitoringTestBase):
    def test_task_number_links_without_ai(self):
        self.ai_off()
        tasks = self.batch(requires_protocol=True, target_qty="40", unit="dona")
        self.send(docx(f"{PROTOCOL}\nQaror: {tasks[0].number} bo'yicha 40 dona ko'chat ekildi."))
        self.work()
        task = self.fresh(tasks[0])
        self.assertTrue(task.has_protocol)
        protocol = Protocol.objects.get()
        self.assertEqual((protocol.status, protocol.method), ("DONE", "TEXT"))
        self.assertEqual(task.documents.count(), 1)
        self.assertIsNone(task.protocol_qty, "without AI the quantity is confirmed by a person")
        self.assertIn("Bayonnoma: bor", self.replies()[-1]["text"])
        self.assertFalse(self.fresh(tasks[1]).has_protocol)

    def test_ai_matches_bands_with_tasks(self):
        first = self.batch(requires_protocol=True, target_qty="1000", unit="dona")
        second = self.batch(title="Ko'cha tozalash", requires_protocol=True)
        self.ai.protocol = {
            "items": [
                {
                    "text": "1 000 dona ko'chat ekildi",
                    "task_id": first[0].number,
                    "confidence": 95,
                    "quantity_stated": True,
                    "quantity": 1000,
                },
                {
                    "text": "Ko'cha tozalandi",
                    "task_id": second[0].number,
                    "confidence": 90,
                    "quantity_stated": True,
                    "quantity": 9,
                },
                {
                    "text": "Boshqa masala",
                    "task_id": first[1].number,
                    "confidence": 99,
                    "quantity_stated": False,
                    "quantity": 0,
                },
            ]
        }
        self.send(docx(f"{PROTOCOL}\n1 000 dona ko'chat ekildi. Ko'cha tozalandi."))
        self.work()
        self.assertEqual((self.fresh(first[0]).has_protocol, self.fresh(second[0]).has_protocol), (True, True))
        self.assertEqual(self.fresh(first[0]).protocol_qty, Decimal(1000))
        self.assertIsNone(self.fresh(second[0]).protocol_qty, "a quantity that is not in the text is dropped")
        self.assertFalse(self.fresh(first[1]).has_protocol, "a protocol never proves another mahalla's task")
        self.assertEqual(TaskDocument.objects.count(), 1)

    def test_unsure_match_is_asked(self):
        tasks = self.batch(requires_protocol=True)
        self.ai.protocol = {
            "items": [
                {
                    "text": "Obodonlashtirish",
                    "task_id": tasks[0].number,
                    "confidence": 30,
                    "quantity_stated": False,
                    "quantity": 0,
                }
            ]
        }
        self.send(docx(PROTOCOL))
        self.work()
        self.assertFalse(self.fresh(tasks[0]).has_protocol)
        intake = Intake.objects.get()
        self.assertEqual(self.buttons()[0], f"mon:p:{intake.pk}:{tasks[0].sequence}")
        self.assertEqual(self.confirm(intake, tasks[0].sequence, sender="902", kind="p").status_code, 403)
        response = self.confirm(intake, tasks[0].sequence, kind="p")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(self.fresh(tasks[0]).has_protocol)
        self.assertEqual(self.confirm(intake, tasks[0].sequence, kind="p").status_code, 409)

    def test_other_document_cannot_be_passed_off_as_a_protocol(self):
        tasks = self.batch(requires_protocol=True)
        self.ai.protocol = {"is_protocol": False}
        self.send(docx("Oddiy xat", name="bayonnoma.docx"))
        self.work()
        intake = Intake.objects.get()
        response = self.confirm(intake, tasks[0].sequence, kind="p")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIn("tekshiruvchi xodim tasdiqlaydi", response.json()["text"])
        task = self.fresh(tasks[0])
        self.assertEqual((task.has_protocol, task.documents.count()), (False, 1))
        # A reviewer decides on the web.
        self.auth(self.reviewer)
        body = {"protocol": str(Protocol.objects.get().pk), "confirmed": True}
        response = self.client.post(f"/api/v1/tasks/{task.pk}/protocol-decision/", body, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(self.fresh(task).has_protocol)
        body["confirmed"] = False
        self.client.post(f"/api/v1/tasks/{task.pk}/protocol-decision/", body, format="json")
        self.assertFalse(self.fresh(task).has_protocol)

    def test_same_protocol_from_another_mahalla(self):
        self.ai_off()
        tasks = self.batch(requires_protocol=True)
        text = f"{PROTOCOL}\n{tasks[0].number} {tasks[1].number}"
        same = docx(text).read()

        def file():
            mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            return SimpleUploadedFile("bayonnoma.docx", same, content_type=mime)

        self.send(file())
        self.work()
        self.send(file(), sender="902")
        self.work()
        self.assertFalse(self.fresh(tasks[1]).has_protocol)
        self.assertIn("boshqa mahalla", self.replies()[-1]["text"])

    def test_photo_of_a_protocol_recognized_by_the_ai(self):
        tasks = self.batch(requires_protocol=True)
        self.ai.kinds = ["protocol"]
        self.ai.protocol = {
            "items": [
                {
                    "text": "Ko'chat ekildi",
                    "task_id": tasks[0].number,
                    "confidence": 92,
                    "quantity_stated": False,
                    "quantity": 0,
                }
            ]
        }
        self.send(photo(1))
        self.work()
        self.assertTrue(self.fresh(tasks[0]).has_protocol)
        self.assertEqual(Protocol.objects.get().method, "AI")

    @skipUnless(shutil.which("tesseract"), "Tesseract o'rnatilmagan")
    def test_scan_is_read_on_our_own_server(self):
        self.ai_off()
        tasks = self.batch(requires_protocol=True)
        page = Image.new("RGB", (1240, 1754), "white")
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 40)
        text = f"BAYONNOMA\nMahalla yig'ilishi\n{tasks[0].number} topshiriq bajarildi"
        ImageDraw.Draw(page).multiline_text((120, 150), text, fill="black", font=font, spacing=30)
        buffer = io.BytesIO()
        page.save(buffer, "PDF", resolution=150)
        self.send(SimpleUploadedFile("skan.pdf", buffer.getvalue(), content_type="application/pdf"))
        self.work()
        protocol = Protocol.objects.get()
        self.assertEqual((protocol.method, protocol.status), ("OCR", "DONE"), protocol.text)
        self.assertTrue(self.fresh(tasks[0]).has_protocol)
        self.assertEqual(self.ai.requests, [])

    def test_web_upload_is_read_too(self):
        self.ai_off()
        [task, *_] = self.batch(requires_protocol=True, requirement="DOCUMENT")
        self.auth(self.head)
        self.client.post(f"/api/v1/tasks/{task.pk}/accept/")
        response = self.client.post(f"/api/v1/tasks/{task.pk}/documents/", {"file": docx(PROTOCOL)}, format="multipart")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertIn("o'qilmoqda", progress.protocol_problem(self.fresh(task)))
        self.work()
        self.assertTrue(self.fresh(task).has_protocol)


class GateTests(MonitoringTestBase):
    def submitted(self, **extra) -> Task:
        """The first mahalla's task with one photo, sent for review."""
        [task, *_] = self.batch(**extra)
        self.ai.intake = {"task_id": task.number}
        self.send(photo(1))
        self.work()
        return self.submit(task)

    def submit(self, task):
        body = {"chat_id": "-1001", "telegram_id": "901", "task": str(task.pk)}
        with self.captureOnCommitCallbacks(execute=True):
            self.response = self.client.post("/api/v1/bot/groups/submit/", body, format="json", **BOT)
            pipeline.process_next()
        return self.fresh(task)

    def test_no_protocol_no_hundred(self):
        task = self.submitted(requires_protocol=True)
        self.assertEqual(self.response.status_code, 400)
        self.assertIn("bayonnomasiz", self.response.json()["detail"])
        self.assertEqual(task.status, "IN_PROGRESS")
        Task.objects.filter(pk=task.pk).update(target_qty=10, confirmed_qty=10)
        self.assertEqual(progress.percent(self.fresh(task)), 90)
        self.send(docx(f"{PROTOCOL}\n{task.number}"))
        self.ai.protocol = {
            "items": [
                {
                    "text": task.number,
                    "task_id": task.number,
                    "confidence": 99,
                    "quantity_stated": False,
                    "quantity": 0,
                }
            ]
        }
        self.work()
        task = self.submit(task)
        self.assertEqual(task.status, "COMPLETED", task.submissions.first().reason)
        self.assertEqual(progress.percent(task), 100)

    def test_reviewer_cannot_approve_without_protocol(self):
        task = self.submitted()
        Task.objects.filter(pk=task.pk).update(status="SUBMITTED", requires_protocol=True)
        submission = task.submissions.first()
        submission.status = "MANUAL_REVIEW"
        submission.save()
        with self.assertRaisesMessage(Exception, "bayonnomasiz"):
            review.decide(self.reviewer, submission, "APPROVED", "")

    def test_estimate_alone_does_not_close(self):
        self.ai.intake = {}
        [task, *_] = self.batch(target_qty="10", unit="dona")
        self.ai.intake = {"task_id": task.number, "qty_visible": True, "estimated_qty": 50}
        self.send(photo(1))
        self.work()
        self.assertEqual(progress.percent(self.fresh(task)), 90)
        task = self.submit(task)
        self.assertEqual(task.status, "MANUAL_REVIEW")
        self.assertIn("tasdiqlanmagan", task.submissions.first().reason)

        url = f"/api/v1/tasks/{task.pk}/confirm-quantity/"
        self.auth(self.head)
        self.assertEqual(self.client.post(url, {"quantity": 10}, format="json").status_code, 403)
        self.auth(self.reviewer)
        data = self.client.post(url, {"quantity": 10}, format="json").json()
        self.assertEqual((data["percent"], data["can_confirm"]), (99, True))
        self.assertIn("xodim tasdiqlagan", data["quantity_text"])
        self.assertTrue(AuditEntry.objects.filter(action="Bajarilgan hajm tasdiqlandi").exists())
        with self.captureOnCommitCallbacks(execute=True):
            review.decide(self.reviewer, task.submissions.first(), "APPROVED", "")
        self.assertEqual(progress.percent(self.fresh(task)), 100)
        self.assertEqual(self.client.post(url, {"quantity": 1}, format="json").status_code, 400)

    def test_portfolio_is_one_pdf_with_photos_and_protocol(self):
        self.ai.intake = {}
        [task, *_] = self.batch(requires_protocol=True)
        self.send(docx(f"{PROTOCOL}\n{task.number} Баённома матни кириллда"))
        self.ai.protocol = {
            "items": [
                {
                    "text": "Ko'chat ekildi",
                    "task_id": task.number,
                    "confidence": 99,
                    "quantity_stated": False,
                    "quantity": 0,
                }
            ]
        }
        self.ai.intake = {"task_id": task.number}
        self.send(photo(1), photo(2), photo(3), album="P")
        self.work()
        task = self.submit(task)
        self.assertEqual(task.status, "COMPLETED")
        self.work()
        row = Portfolio.objects.get(task=task)
        self.assertEqual(row.status, "DONE", row.note)
        reader = PdfReader(row.file.open("rb"))
        self.assertEqual((len(reader.pages), row.pages), (4, 4), "cover, protocol, two pages of photos")
        text = "\n".join(page.extract_text() for page in reader.pages)
        for part in (task.number, "Bahor", "100%", "№7", "Баённома матни кириллда", "Yuborilgan:"):
            self.assertIn(part, text)
        self.assertEqual(sum(len(page.images) for page in reader.pages), 3)
        [(chat, name, content)] = [item for item in self.sent_files if item[1].endswith(f"{task.number}.pdf")]
        self.assertEqual((chat, content[:4]), ("-1001", b"%PDF"))

        self.auth(self.deputy)
        data = self.client.get(f"/api/v1/tasks/{task.pk}/monitoring/").json()
        self.assertEqual((data["percent"], data["portfolio"]["pages"]), (100, 4))
        download = self.client.get(data["portfolio"]["url"])
        self.assertEqual(b"".join(download.streaming_content)[:4], b"%PDF")
        self.assertEqual(self.client.post(f"/api/v1/tasks/{task.pk}/portfolio/").status_code, 202)
        self.work()
        row.refresh_from_db()
        self.assertEqual((row.version, row.status), (2, "DONE"))
        self.auth(self.other_deputy)
        self.assertEqual(self.client.get(f"/api/v1/tasks/{task.pk}/monitoring/").status_code, 404)

    def test_cancelled_task_gets_a_pdf_that_is_not_sent(self):
        [task, *_] = self.batch()
        self.ai.intake = {"task_id": task.number}
        self.send(photo(1))
        self.work()
        self.auth(self.mayor)
        response = self.client.post(f"/api/v1/tasks/{task.pk}/cancel/", {"reason": "Kerak emas"}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.work()
        self.assertEqual(Portfolio.objects.get(task=task).status, "DONE")
        self.assertEqual(self.sent_files, [])


class RatingTests(MonitoringTestBase):
    def prepare(self) -> list[Task]:
        tasks = self.batch()
        now = timezone.now()
        Task.objects.filter(pk=tasks[2].pk).update(status="COMPLETED", completed_at=now - timedelta(hours=2))
        Task.objects.filter(pk=tasks[1].pk).update(status="COMPLETED", completed_at=now - timedelta(hours=1))
        return tasks

    def test_order_first_and_not_started(self):
        tasks = self.prepare()
        result = rating.rank(Task.objects.filter(batch=tasks[0].batch))
        self.assertEqual([row.name for row in result.rows], ["Tinchlik", "Guliston", "Bahor"])
        self.assertEqual((result.first.name, result.not_started, result.average), ("Tinchlik", 1, 67))

        self.auth(self.deputy)
        data = self.client.get(f"/api/v1/rating/?batch={tasks[0].batch_id}").json()
        self.assertEqual([row["percent"] for row in data["rows"]], [100, 100, 0])
        self.auth(self.other_deputy)
        self.assertEqual(self.client.get("/api/v1/rating/").json()["rows"], [])
        self.auth(self.head)
        self.assertEqual(self.client.get("/api/v1/rating/").status_code, 403)

    def test_daily_message_is_sent_once(self):
        self.prepare()
        now = timezone.localtime()
        settings = PlatformSettings.load()

        def at(hour):
            with mock.patch("apps.monitoring.rating.timezone.localtime", return_value=now.replace(hour=hour, minute=5)):
                with self.captureOnCommitCallbacks(execute=True):
                    return rating.send_scheduled()

        with mock.patch("apps.monitoring.rating._fmt", lambda value: "24.12.2026 19:00"):
            self.assertEqual([at(18), at(19), at(20), at(23)], [0, 1, 0, 0])
        text = self.replies()[-1]["text"]
        self.assertIn("Birinchi bo'lib 100%: Tinchlik", text)
        self.assertIn("Boshlamagan: 1 ta", text)
        TelegramDelivery.objects.filter(key__startswith="rating:").delete()
        settings.group_rating = False
        settings.save()
        self.assertEqual(at(19), 0)

    def test_long_rating_is_split(self):
        self.prepare()
        with mock.patch("apps.monitoring.rating.LIMIT", 150):
            messages = rating.group_messages(self.group)
        self.assertGreater(len(messages), 1)
        self.assertTrue(all(len(text) <= 150 for text in messages[1:]), messages)

    def test_command(self):
        self.prepare()
        body = {"chat_id": "-1001", "telegram_id": "901"}
        data = self.client.post("/api/v1/bot/groups/rating/", body, format="json", **BOT).json()
        self.assertEqual((data["monitored"], len(data["messages"])), (True, 1))


class LegacyTests(MonitoringTestBase):
    def test_group_without_monitoring_works_as_before(self):
        TelegramGroup.objects.update(monitoring=False)
        tasks = self.batch()
        self.assertEqual(len(self.replies()), 3, "one post per task")
        post = TaskGroupMessage.objects.get(task=tasks[0]).message_id
        body = {"chat_id": "-1001", "sender_telegram_id": "777", "reply_to_message_id": post, "file": photo(1)}
        response = self.client.post("/api/v1/bot/groups/upload/", body, format="multipart", **BOT)
        self.assertEqual(response.status_code, 201, response.content)
        self.send(photo(2), expect=409)
        self.assertEqual(TaskBatch.objects.count(), 1)


class PercentTests(SimpleTestCase):
    def percent(self, documents=0, **fields):
        task = Task(**fields)
        task.documents_count = documents
        return progress.percent(task)

    def test_steps(self):
        self.assertEqual(self.percent(status="NEW"), 0)
        self.assertEqual(self.percent(status="IN_PROGRESS"), 10)
        self.assertEqual(self.percent(1, status="IN_PROGRESS"), 50)
        self.assertEqual(self.percent(1, status="AI_PROCESSING"), 90)
        self.assertEqual(self.percent(1, status="REJECTED"), 50)
        self.assertEqual(self.percent(1, status="COMPLETED"), 100)
        self.assertEqual(self.percent(1, status="COMPLETED", requires_protocol=True), 90)
        self.assertEqual(self.percent(status="CANCELLED"), 0)

    def test_quantity_priority(self):
        base = {"status": "IN_PROGRESS", "target_qty": Decimal(10), "estimated_qty": Decimal(10)}
        self.assertEqual(self.percent(1, **base), 90)
        self.assertEqual(self.percent(1, **base, protocol_qty=Decimal(4)), 40)
        self.assertEqual(self.percent(1, **base, protocol_qty=Decimal(4), confirmed_qty=Decimal(7)), 70)
        self.assertEqual(self.percent(1, **base, confirmed_qty=Decimal(12)), 99)
