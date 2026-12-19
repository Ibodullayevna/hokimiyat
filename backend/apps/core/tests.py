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
        roles = {row["role"]: row for row in self.client.get("/api/v1/roles/").json()}
        self.assertIn("ACCEPT_TASK", roles["EXECUTOR"]["permissions"])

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
            self.client.patch(f"/api/v1/groups/{response.json()['id']}/", {"status": "ACTIVE"}).status_code, 403
        )

    def test_audit_visibility(self):
        self.create_task()
        self.auth(self.executor)
        self.assertEqual(self.client.get("/api/v1/audit/").status_code, 403)
        self.auth(self.mayor)
        entries = self.client.get("/api/v1/audit/?category=TASK").json()["results"]
        self.assertTrue(any(e["action"] == "Topshiriq yaratildi" for e in entries))
