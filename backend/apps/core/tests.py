from io import StringIO
from unittest import mock

from django.core.management import call_command

from apps.accounts.models import User
from apps.core import build
from apps.core.models import Deployment
from apps.core.permissions import Role
from apps.core.testing import APITestBase


class PlatformTests(APITestBase):
    def test_health_is_public(self):
        self.assertEqual(self.client.get("/api/v1/health/").json(), {"status": "ok"})

    def test_swagger_and_schema(self):
        self.assertEqual(self.client.get("/api/schema/").status_code, 200)
        self.assertEqual(self.client.get("/api/docs/").status_code, 200)
        self.assertEqual(self.client.get("/api/redoc/").status_code, 200)

    def test_cors_headers_for_frontend_origin(self):
        response = self.client.options(
            "/api/v1/auth/login/",
            HTTP_ORIGIN="http://localhost:5173",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
        )
        self.assertEqual(response.headers.get("access-control-allow-origin"), "http://localhost:5173")

    def test_cors_rejects_unknown_origin(self):
        response = self.client.get("/api/v1/health/", HTTP_ORIGIN="https://evil.example")
        self.assertNotIn("access-control-allow-origin", response.headers)

    def test_settings_admin_only_write(self):
        self.auth(self.executor)
        self.assertEqual(self.client.get("/api/v1/settings/").status_code, 200)
        self.assertEqual(self.client.patch("/api/v1/settings/", {"file_limit_mb": 50}, format="json").status_code, 403)

        self.auth(self.admin)
        response = self.client.patch(
            "/api/v1/settings/", {"file_limit_mb": 50, "holidays": ["2027-01-01"]}, format="json"
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["file_limit_mb"], 50)
        self.assertEqual(self.client.patch("/api/v1/settings/", {"file_limit_mb": 500}, format="json").status_code, 400)

    def test_roles(self):
        self.auth(self.executor)
        roles = {row["code"]: row for row in self.client.get("/api/v1/roles/").json()["results"]}
        self.assertIn("ACCEPT_TASK", roles["EXECUTOR"]["permissions"])
        self.assertEqual(roles["EXECUTOR"]["users_count"], 2)

    def test_system_info_needs_permission(self):
        self.auth(self.executor)
        self.assertEqual(self.client.get("/api/v1/system/info/").status_code, 403)
        call_command("record_deployment", stdout=StringIO())
        call_command("record_deployment", stdout=StringIO())
        self.auth(self.admin)
        body = self.client.get("/api/v1/system/info/").json()
        self.assertEqual(body["version"], build.app_version())
        self.assertEqual(len(body["deployments"]), 1)
        self.assertEqual(body["deployed_at"], body["deployments"][0]["deployed_at"])
        with mock.patch.dict("os.environ", {"GIT_COMMIT": "abc1234"}):
            call_command("record_deployment", stdout=StringIO())
        self.assertEqual(Deployment.objects.count(), 2)

    def test_direction_management(self):
        self.auth(self.admin)
        response = self.client.post("/api/v1/directions/", {"name": "Yangi yo'nalish"}, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["code"], "yangi-yonalish")
        url = f"/api/v1/directions/{response.json()['id']}/"
        self.assertEqual(self.client.post("/api/v1/directions/", {"name": "yangi YO'NALISH"}).status_code, 400)

        # An executor cannot lead a direction; nor can a deputy of another one.
        for user in (self.executor, self.other_deputy):
            self.assertEqual(self.client.patch(url, {"deputy": str(user.pk)}, format="json").status_code, 400)
        free = User.objects.create_user(username="free", full_name="Free", role=Role.DEPUTY)
        self.assertEqual(self.client.patch(url, {"deputy": str(free.pk)}, format="json").status_code, 200)
        free.refresh_from_db()
        self.assertEqual(str(free.direction_id), response.json()["id"])

        self.create_task()
        self.auth(self.admin)
        self.assertEqual(self.client.delete(f"/api/v1/directions/{self.finance.pk}/").status_code, 409)
        self.assertEqual(self.client.delete(url).status_code, 204)

    def test_directions_read_any_write_admin(self):
        self.auth(self.executor)
        self.assertEqual(self.client.get("/api/v1/directions/").status_code, 200)
        self.assertEqual(self.client.post("/api/v1/directions/", {"code": "x", "name": "X"}).status_code, 403)
        self.auth(self.admin)
        self.assertEqual(self.client.post("/api/v1/directions/", {"code": "x", "name": "X"}).status_code, 201)
        self.assertEqual(self.client.delete(f"/api/v1/directions/{self.finance.pk}/").status_code, 204)

    def test_groups_managed_by_admin(self):
        self.auth(self.admin)
        response = self.client.post(
            "/api/v1/groups/", {"name": "Yangi guruh", "telegram_id": "-1009", "direction": str(self.social.pk)}
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.auth(self.deputy)
        self.assertEqual(
            self.client.patch(f"/api/v1/groups/{response.json()['id']}/", {"status": "ACTIVE"}).status_code, 404
        )

    def test_audit_visibility(self):
        self.create_task()
        self.auth(self.executor)
        self.assertEqual(self.client.get("/api/v1/audit/").status_code, 403)
        self.auth(self.mayor)
        entries = self.client.get("/api/v1/audit/?category=TASK").json()["results"]
        self.assertTrue(any(e["action"] == "Topshiriq yaratildi" for e in entries))
