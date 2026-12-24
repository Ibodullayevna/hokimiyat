from datetime import datetime, timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from apps.core.testing import APITestBase
from apps.tasks.models import Task, TaskDelay

PDF = b"%PDF-1.4 test document"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


def upload(name="Hisobot.pdf", content=PDF, mime="application/pdf"):
    return SimpleUploadedFile(name, content, content_type=mime)


class TaskWorkflowTests(APITestBase):
    def url(self, task, suffix=""):
        return f"/api/v1/tasks/{task['id']}/{suffix}"

    def test_full_happy_path(self):
        task = self.create_task(requirement="SIGNED_PDF")
        self.assertEqual(task["status"], "NEW")
        self.assertEqual(task["number"], "T-00001")
        self.assertTrue(task["is_mayor_task"])

        self.auth(self.executor)
        self.assertEqual(self.client.post(self.url(task, "accept/")).json()["status"], "IN_PROGRESS")

        # No document yet -> submission rejected.
        self.assertEqual(self.client.post(self.url(task, "submit/"), {}, format="json").status_code, 400)

        response = self.client.post(self.url(task, "documents/"), {"file": upload()}, format="multipart")
        self.assertEqual(response.status_code, 201, response.content)
        document = response.json()
        self.assertEqual(document["version"], 1)
        self.assertEqual(len(document["checksum"]), 64)

        response = self.client.post(self.url(task, "submit/"), {"report_text": "Tayyor"}, format="json")
        self.assertEqual(response.json()["status"], "DEPUTY_REVIEW")

        # Final signer cannot sign before the deputy.
        self.auth(self.final)
        self.assertEqual(self.client.post(self.url(task, "sign/")).status_code, 403)

        self.auth(self.deputy)
        self.assertEqual(self.client.post(self.url(task, "sign/")).json()["status"], "FINAL_REVIEW")

        self.auth(self.final)
        response = self.client.post(self.url(task, "sign/"))
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body["status"], "COMPLETED")
        self.assertIsNotNone(body["completed_at"])
        self.assertEqual([s["stage"] for s in body["current_signatures"]], ["DEPUTY", "FINAL"])
        self.assertEqual(body["current_signatures"][1]["document_hashes"], [document["checksum"]])
        actions = [e["action"] for e in body["timeline"]]
        self.assertEqual(actions[0], "Topshiriq yaratildi")
        self.assertEqual(actions[-1], "Yakuniy imzo qo'yildi")

    def test_executor_cannot_create_and_deputy_limited_to_direction(self):
        self.auth(self.executor)
        response = self.client.post("/api/v1/tasks/", {}, format="json")
        self.assertEqual(response.status_code, 400)  # validation first, then permission
        self.auth(self.deputy)
        response = self.client.post(
            "/api/v1/tasks/",
            {
                "title": "X",
                "description": "Y",
                "direction": str(self.social.pk),
                "executor": str(self.other_executor.pk),
                "due_at": (timezone.now() + timedelta(days=1)).isoformat(),
                "requirement": "TEXT_ONLY",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_executor_role_required_for_create(self):
        self.auth(self.executor)
        response = self.client.post(
            "/api/v1/tasks/",
            {
                "title": "X",
                "description": "Y",
                "direction": str(self.finance.pk),
                "executor": str(self.executor.pk),
                "due_at": (timezone.now() + timedelta(days=1)).isoformat(),
                "requirement": "TEXT_ONLY",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_past_due_date_rejected(self):
        self.auth(self.mayor)
        response = self.client.post(
            "/api/v1/tasks/",
            {
                "title": "X",
                "description": "Y",
                "direction": str(self.finance.pk),
                "executor": str(self.executor.pk),
                "due_at": (timezone.now() - timedelta(days=1)).isoformat(),
                "requirement": "TEXT_ONLY",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_visibility(self):
        finance_task = self.create_task()
        social_task = self.create_task(direction=self.social, executor=self.other_executor)

        def ids(user):
            self.auth(user)
            return {row["id"] for row in self.client.get("/api/v1/tasks/").json()["results"]}

        self.assertEqual(ids(self.mayor), {finance_task["id"], social_task["id"]})
        self.assertEqual(ids(self.final), {finance_task["id"], social_task["id"]})
        self.assertEqual(ids(self.deputy), {finance_task["id"]})
        self.assertEqual(ids(self.executor), {finance_task["id"]})
        self.assertEqual(ids(self.admin), {finance_task["id"], social_task["id"]})

        self.auth(self.executor)
        self.assertEqual(self.client.get(f"/api/v1/tasks/{social_task['id']}/").status_code, 404)

    def test_return_and_resubmit_increments_round(self):
        task = self.create_task(requirement="TEXT_ONLY")
        self.auth(self.executor)
        self.client.post(self.url(task, "accept/"))
        self.client.post(self.url(task, "submit/"), {"report_text": "v1"}, format="json")

        self.auth(self.deputy)
        self.assertEqual(self.client.post(self.url(task, "return/"), {"reason": ""}, format="json").status_code, 400)
        body = self.client.post(self.url(task, "return/"), {"reason": "Aniqlashtiring"}, format="json").json()
        self.assertEqual(body["status"], "RETURNED")
        self.assertEqual(body["approval_round"], 2)
        self.assertEqual(body["return_reason"], "Aniqlashtiring")

        self.auth(self.executor)
        body = self.client.post(self.url(task, "submit/"), {"report_text": "v2"}, format="json").json()
        self.assertEqual(body["status"], "DEPUTY_REVIEW")

    def test_new_document_after_signature_requires_resign(self):
        task = self.create_task(requirement="DOCUMENT")
        self.auth(self.executor)
        self.client.post(self.url(task, "accept/"))
        self.client.post(self.url(task, "documents/"), {"file": upload()}, format="multipart")
        self.client.post(self.url(task, "submit/"), {}, format="json")
        self.auth(self.deputy)
        self.client.post(self.url(task, "sign/"))

        self.auth(self.executor)
        response = self.client.post(self.url(task, "documents/"), {"file": upload()}, format="multipart")
        self.assertEqual(response.json()["version"], 2)
        detail = self.client.get(self.url(task)).json()
        self.assertEqual(detail["status"], "DEPUTY_REVIEW")
        self.assertEqual(detail["approval_round"], 2)
        self.assertEqual(detail["current_signatures"], [])
        self.assertEqual(sum(d["is_current"] for d in detail["documents"]), 1)

    def test_upload_validation(self):
        task = self.create_task(requirement="LIVE_PHOTO")
        self.auth(self.executor)
        # NEW tasks do not accept documents.
        response = self.client.post(self.url(task, "documents/"), {"file": upload()}, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.client.post(self.url(task, "accept/"))

        bad = upload("virus.exe", b"MZ", "application/octet-stream")
        self.assertEqual(
            self.client.post(self.url(task, "documents/"), {"file": bad}, format="multipart").status_code, 400
        )

        photo = upload("photo.png", PNG, "image/png")
        self.assertEqual(
            self.client.post(self.url(task, "documents/"), {"file": photo}, format="multipart").status_code, 400
        )
        photo = upload("photo.png", PNG, "image/png")
        response = self.client.post(
            self.url(task, "documents/"),
            {"file": photo, "live_photo": True, "captured_at": timezone.now().isoformat(), "capture_location": "40,64"},
            format="multipart",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertTrue(response.json()["live_photo"])

    def test_cancel_and_deadline(self):
        task = self.create_task()
        self.auth(self.executor)
        self.assertEqual(self.client.post(self.url(task, "cancel/"), {"reason": "x"}, format="json").status_code, 403)

        new_due = (timezone.now() + timedelta(days=10)).isoformat()
        self.auth(self.final)
        self.assertEqual(
            self.client.post(self.url(task, "change-deadline/"), {"due_at": new_due}, format="json").status_code, 400
        )
        body = self.client.post(
            self.url(task, "change-deadline/"), {"due_at": new_due, "reason": "Hajm katta"}, format="json"
        ).json()
        self.assertTrue(body["is_extended"])

        self.auth(self.mayor)
        body = self.client.post(self.url(task, "cancel/"), {"reason": "Dolzarb emas"}, format="json").json()
        self.assertEqual(body["status"], "CANCELLED")
        self.assertEqual(self.client.post(self.url(task, "cancel/"), {"reason": "x"}, format="json").status_code, 400)

    def test_comments(self):
        task = self.create_task()
        self.auth(self.executor)
        response = self.client.post(self.url(task, "comments/"), {"text": "Savol bor"}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(len(self.client.get(self.url(task, "comments/")).json()), 1)
        self.auth(self.other_deputy)
        self.assertEqual(self.client.post(self.url(task, "comments/"), {"text": "x"}, format="json").status_code, 404)

    def test_bulk_sign_requires_viewed_documents(self):
        tasks = []
        for _ in range(2):
            task = self.create_task(requirement="DOCUMENT")
            self.auth(self.executor)
            self.client.post(self.url(task, "accept/"))
            self.client.post(self.url(task, "documents/"), {"file": upload()}, format="multipart")
            self.client.post(self.url(task, "submit/"), {}, format="json")
            self.auth(self.deputy)
            self.client.post(self.url(task, "sign/"))
            tasks.append(task)

        ids = [t["id"] for t in tasks]
        self.auth(self.deputy)
        self.assertEqual(
            self.client.post("/api/v1/tasks/bulk-sign/", {"task_ids": ids}, format="json").status_code, 403
        )

        self.auth(self.final)
        response = self.client.post("/api/v1/tasks/bulk-sign/", {"task_ids": ids}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("ko'rilmagan", response.json()["detail"])

        for task in tasks:
            for document in self.client.get(self.url(task, "documents/")).json():
                view = self.client.post(self.url(task, f"documents/{document['id']}/view/"))
                self.assertEqual(view.status_code, 200, view.content)

        response = self.client.post("/api/v1/tasks/bulk-sign/", {"task_ids": ids}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual({row["status"] for row in response.json()}, {"COMPLETED"})

    def test_delay_recorded_when_stage_overdue(self):
        task = self.create_task()
        Task.objects.filter(pk=task["id"]).update(stage_due_at=timezone.now() - timedelta(hours=2))
        self.auth(self.executor)
        self.client.post(self.url(task, "accept/"))
        delay = TaskDelay.objects.get(task_id=task["id"])
        self.assertEqual(delay.stage, "ACCEPTANCE")
        self.assertGreaterEqual(delay.minutes, 119)

    def test_filters_and_dashboard(self):
        task = self.create_task()
        self.create_task(direction=self.social, executor=self.other_executor)
        Task.objects.filter(pk=task["id"]).update(due_at=timezone.now() - timedelta(days=1))

        self.auth(self.mayor)
        overdue = self.client.get("/api/v1/tasks/?overdue=true").json()["results"]
        self.assertEqual([row["id"] for row in overdue], [task["id"]])
        by_status = self.client.get("/api/v1/tasks/?status=NEW&status=COMPLETED").json()
        self.assertEqual(by_status["count"], 2)

        stats = self.client.get("/api/v1/dashboard/").json()
        self.assertEqual(stats["total"], 2)
        self.assertEqual(stats["overdue"], 1)
        self.assertEqual(stats["by_status"]["NEW"], 2)

        self.auth(self.executor)
        awaiting = self.client.get("/api/v1/tasks/?awaiting_me=true").json()
        self.assertEqual(awaiting["count"], 1)


class ExtensionTests(APITestBase):
    def setUp(self):
        self.task = self.create_task(days=2)
        self.auth(self.executor)
        self.client.post(f"/api/v1/tasks/{self.task['id']}/accept/")

    def request_extension(self, days=5):
        return self.client.post(
            "/api/v1/extension-requests/",
            {
                "task": self.task["id"],
                "requested_due_at": (timezone.now() + timedelta(days=days)).isoformat(),
                "reason": "Ma'lumot kutilmoqda",
            },
            format="json",
        )

    def test_full_extension_flow(self):
        response = self.request_extension()
        self.assertEqual(response.status_code, 201, response.content)
        extension = response.json()
        self.assertEqual(extension["status"], "DEPUTY_REVIEW")
        self.assertEqual(self.request_extension().status_code, 400)  # one active request per task

        self.auth(self.final)
        decide = f"/api/v1/extension-requests/{extension['id']}/decide/"
        self.assertEqual(self.client.post(decide, {"approved": True, "reason": "ok"}, format="json").status_code, 400)

        self.auth(self.deputy)
        response = self.client.post(
            f"/api/v1/extension-requests/{extension['id']}/opinion/", {"opinion": "Asosli"}, format="json"
        )
        self.assertEqual(response.json()["status"], "FINAL_REVIEW")

        self.auth(self.final)
        response = self.client.post(decide, {"approved": True, "reason": "Rozi"}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "APPROVED")

        task = Task.objects.get(pk=self.task["id"])
        self.assertTrue(task.is_extended)
        self.assertEqual(task.due_at, datetime.fromisoformat(extension["requested_due_at"]))

    def test_must_be_later_than_current_due(self):
        self.assertEqual(self.request_extension(days=1).status_code, 400)

    def test_reject(self):
        extension = self.request_extension().json()
        self.auth(self.deputy)
        self.client.post(f"/api/v1/extension-requests/{extension['id']}/opinion/", {"opinion": "Yo'q"}, format="json")
        self.auth(self.final)
        response = self.client.post(
            f"/api/v1/extension-requests/{extension['id']}/decide/",
            {"approved": False, "reason": "Asossiz"},
            format="json",
        )
        self.assertEqual(response.json()["status"], "REJECTED")
        self.assertFalse(Task.objects.get(pk=self.task["id"]).is_extended)


class InboxTests(APITestBase):
    def receive(self, **extra):
        data = {"file": upload("Telegram.pdf"), "sender_name": "Mas'ul xodim", "group_telegram_id": "-1001"}
        data.update(extra)
        return self.client.post(
            "/api/v1/inbox/receive/", data, format="multipart", **{"HTTP_X_BOT_SECRET": "bot-secret"}
        )

    def test_receive_requires_bot_secret(self):
        response = self.client.post(
            "/api/v1/inbox/receive/", {"file": upload(), "sender_name": "x"}, format="multipart"
        )
        self.assertIn(response.status_code, {401, 403})

    def test_receive_and_attach(self):
        response = self.receive()
        self.assertEqual(response.status_code, 201, response.content)
        item = response.json()
        self.assertEqual(item["direction"], str(self.finance.pk))

        task = self.create_task(requirement="SIGNED_PDF")
        self.auth(self.executor)
        self.client.post(f"/api/v1/tasks/{task['id']}/accept/")

        self.auth(self.other_deputy)
        self.assertEqual(self.client.get("/api/v1/inbox/").json()["count"], 0)

        self.auth(self.executor)
        self.assertEqual(self.client.get("/api/v1/inbox/").json()["count"], 0)

        self.auth(self.deputy)
        self.assertEqual(self.client.get("/api/v1/inbox/").json()["count"], 1)
        response = self.client.post(f"/api/v1/inbox/{item['id']}/attach/", {"task": task["id"]}, format="json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["channel"], "TELEGRAM")
        self.assertEqual(self.client.get("/api/v1/inbox/").json()["count"], 0)
        response = self.client.post(f"/api/v1/inbox/{item['id']}/attach/", {"task": task["id"]}, format="json")
        self.assertEqual(response.status_code, 400)

        self.auth(self.executor)
        submitted = self.client.post(f"/api/v1/tasks/{task['id']}/submit/", {}, format="json")
        self.assertEqual(submitted.json()["status"], "DEPUTY_REVIEW")


class FileAndListTests(APITestBase):
    def test_full_list_and_signed_download(self):
        task = self.create_task(requirement="DOCUMENT")
        self.auth(self.executor)
        self.client.post(f"/api/v1/tasks/{task['id']}/accept/")
        self.client.post(f"/api/v1/tasks/{task['id']}/documents/", {"file": upload()}, format="multipart")

        rows = self.client.get("/api/v1/tasks/?full=true").json()["results"]
        self.assertEqual(len(rows[0]["documents"]), 1)
        self.assertIn("timeline", rows[0])
        url = rows[0]["documents"][0]["url"]
        self.assertIn("/api/v1/files/", url)

        self.client.force_authenticate(None)
        response = self.client.get(url.replace("http://testserver", ""))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), PDF)
        self.assertIn("inline", response["Content-Disposition"])

        tampered = url.replace("http://testserver", "")[:-3] + "xx/"
        self.assertEqual(self.client.get(tampered).status_code, 404)

    def test_admin_creates_user_without_username(self):
        self.auth(self.admin)
        response = self.client.post(
            "/api/v1/users/",
            {"full_name": "Yangi", "role": "EXECUTOR", "phone": "+998901230000", "direction": str(self.finance.pk)},
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertTrue(response.json()["username"].startswith("u"))

    def test_mahalla_manager_sync(self):
        from apps.organization.models import Mahalla

        self.auth(self.admin)
        other = Mahalla.objects.create(name="Boshqa", manager=self.executor)
        response = self.client.patch(
            f"/api/v1/mahallas/{self.mahalla.pk}/", {"manager": str(self.executor.pk)}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        other.refresh_from_db()
        self.executor.refresh_from_db()
        self.assertIsNone(other.manager_id)
        self.assertEqual(self.executor.mahalla_id, self.mahalla.pk)
