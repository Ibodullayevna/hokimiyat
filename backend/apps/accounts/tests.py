from datetime import timedelta

from django.test import override_settings
from django.utils import timezone

from apps.accounts.models import RegistrationRequest, User
from apps.core.permissions import Role
from apps.core.testing import PASSWORD, APITestBase


@override_settings(AUTH_PASSWORD_LOGIN_ENABLED=True)
class PasswordAuthTests(APITestBase):
    def test_login_returns_tokens_and_profile(self):
        response = self.client.post("/api/v1/auth/login/", {"username": "deputy", "password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("access", body)
        self.assertIn("refresh", body)
        self.assertEqual(body["user"]["role"], "DEPUTY")
        self.assertIn("FIRST_SIGN", body["user"]["permissions"])

        me = self.client.get("/api/v1/auth/me/", HTTP_AUTHORIZATION=f"Bearer {body['access']}")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["username"], "deputy")

    @override_settings(AUTH_PASSWORD_LOGIN_ENABLED=False)
    def test_password_login_disabled_by_default(self):
        response = self.client.post("/api/v1/auth/login/", {"username": "deputy", "password": PASSWORD})
        self.assertEqual(response.status_code, 403)

    def test_wrong_password_rejected(self):
        response = self.client.post("/api/v1/auth/login/", {"username": "deputy", "password": "nope"})
        self.assertEqual(response.status_code, 401)

    def test_unauthenticated_requests_rejected(self):
        self.assertEqual(self.client.get("/api/v1/tasks/").status_code, 401)

    def test_refresh_and_logout_blacklists_token(self):
        tokens = self.client.post("/api/v1/auth/login/", {"username": "mayor", "password": PASSWORD}).json()
        refreshed = self.client.post("/api/v1/auth/refresh/", {"refresh": tokens["refresh"]})
        self.assertEqual(refreshed.status_code, 200)
        new_refresh = refreshed.json()["refresh"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {refreshed.json()['access']}")
        self.assertEqual(self.client.post("/api/v1/auth/logout/", {"refresh": new_refresh}).status_code, 205)
        self.client.credentials()
        self.assertEqual(self.client.post("/api/v1/auth/refresh/", {"refresh": new_refresh}).status_code, 401)

    def test_me_patch_cannot_change_role(self):
        self.auth(self.executor)
        response = self.client.patch("/api/v1/auth/me/", {"full_name": "Yangi Ism", "role": "ADMIN"}, format="json")
        self.assertEqual(response.status_code, 200)
        self.executor.refresh_from_db()
        self.assertEqual(self.executor.full_name, "Yangi Ism")
        self.assertEqual(self.executor.role, Role.EXECUTOR)

    def test_change_password(self):
        self.auth(self.executor)
        response = self.client.post(
            "/api/v1/auth/change-password/",
            {"old_password": PASSWORD, "new_password": "Another-Strong-Pass-1"},
            format="json",
        )
        self.assertEqual(response.status_code, 204)
        self.executor.refresh_from_db()
        self.assertTrue(self.executor.check_password("Another-Strong-Pass-1"))


class UserManagementTests(APITestBase):
    def test_admin_creates_user(self):
        self.auth(self.admin)
        response = self.client.post(
            "/api/v1/users/",
            {
                "username": "newbie",
                "full_name": "Yangi Xodim",
                "role": "EXECUTOR",
                "direction": str(self.finance.pk),
                "password": "Very-Strong-Pass-9",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertNotIn("password", response.json())
        self.assertTrue(User.objects.get(username="newbie").check_password("Very-Strong-Pass-9"))

    def test_deputy_requires_direction(self):
        self.auth(self.admin)
        response = self.client.post(
            "/api/v1/users/", {"username": "dep", "full_name": "Dep", "role": "DEPUTY"}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_executor_cannot_list_users(self):
        self.auth(self.executor)
        self.assertEqual(self.client.get("/api/v1/users/").status_code, 403)

    def test_deputy_sees_only_own_direction(self):
        self.auth(self.deputy)
        response = self.client.get("/api/v1/users/")
        self.assertEqual(response.status_code, 200)
        ids = {row["id"] for row in response.json()["results"]}
        self.assertIn(str(self.executor.pk), ids)
        self.assertNotIn(str(self.other_executor.pk), ids)

    def test_deputy_adds_staff_only_to_own_cabinet(self):
        self.auth(self.deputy)
        payload = {"full_name": "Yangi xodim", "phone": "+998901112255", "direction": str(self.social.pk)}
        response = self.client.post("/api/v1/users/", payload, format="json")
        self.assertIn(response.status_code, (201, 403))
        self.assertFalse(User.objects.filter(phone="+998901112255", direction=self.social).exists())
        payload = {"full_name": "Boshliq", "phone": "+998901112256", "role": "ADMIN"}
        self.assertEqual(self.client.post("/api/v1/users/", payload, format="json").status_code, 403)

    def test_executor_cannot_create_users(self):
        self.auth(self.executor)
        response = self.client.post("/api/v1/users/", {"full_name": "X", "phone": "+998901112257"}, format="json")
        self.assertEqual(response.status_code, 403)

    def test_delete_deactivates(self):
        self.auth(self.admin)
        self.assertEqual(self.client.delete(f"/api/v1/users/{self.other_executor.pk}/").status_code, 204)
        self.other_executor.refresh_from_db()
        self.assertFalse(self.other_executor.is_active)
        self.assertTrue(self.other_executor.is_blocked)

    def test_access_states(self):
        self.auth(self.admin)
        payload = {"full_name": "Aziz", "phone": "+998901112244", "active": False}
        created = self.client.post("/api/v1/users/", payload, format="json").json()
        self.assertEqual((created["active"], created["blocked"]), (False, False))
        url = f"/api/v1/users/{created['id']}/"
        for body, expected in [
            ({"active": False}, (False, False)),  # saving a waiting employee keeps them waiting
            ({"position": "Bosh mutaxassis"}, (False, False)),
            ({"active": True}, (True, False)),
            ({"active": False}, (False, True)),  # switching an active employee off blocks them
            ({"active": False}, (False, True)),
            ({"active": False, "blocked": False}, (False, False)),
            ({"active": False, "blocked": True}, (False, True)),
            ({"active": True, "blocked": False}, (True, False)),
        ]:
            saved = self.client.patch(url, body, format="json").json()
            self.assertEqual((saved["active"], saved["blocked"]), expected, body)

    def test_import(self):
        self.auth(self.admin)
        response = self.client.post(
            "/api/v1/users/import/",
            {
                "employees": [
                    {"username": "imp1", "full_name": "Imp 1", "role": "EXECUTOR"},
                    {"username": "imp2", "full_name": "Imp 2", "role": "EXECUTOR", "telegram_id": "777"},
                ]
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(len(response.json()), 2)


class DelegationTests(APITestBase):
    def test_substitute_can_sign_on_behalf(self):
        task = self.create_task(requirement="TEXT_ONLY")
        self.auth(self.executor)
        self.client.post(f"/api/v1/tasks/{task['id']}/accept/")
        self.client.post(f"/api/v1/tasks/{task['id']}/submit/", {"report_text": "Bajarildi"}, format="json")

        # other_deputy (social) cannot sign a finance task...
        self.auth(self.other_deputy)
        self.assertEqual(self.client.post(f"/api/v1/tasks/{task['id']}/sign/").status_code, 404)

        # ...until the finance deputy delegates authority.
        self.auth(self.admin)
        response = self.client.post(
            "/api/v1/delegations/",
            {
                "owner": str(self.deputy.pk),
                "substitute": str(self.other_deputy.pk),
                "start": (timezone.now() - timedelta(hours=1)).isoformat(),
                "end": (timezone.now() + timedelta(days=1)).isoformat(),
                "reason": "Ta'til",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        delegation_id = response.json()["id"]

        self.auth(self.other_deputy)
        me = self.client.get("/api/v1/auth/me/").json()
        self.assertEqual(me["acting_for"][0]["user_id"], str(self.deputy.pk))
        signed = self.client.post(f"/api/v1/tasks/{task['id']}/sign/")
        self.assertEqual(signed.status_code, 200, signed.content)
        signature = signed.json()["signatures"][0]
        self.assertEqual(signature["on_behalf_of"], str(self.deputy.pk))

        self.auth(self.admin)
        self.assertEqual(self.client.post(f"/api/v1/delegations/{delegation_id}/revoke/").status_code, 200)

    def test_only_admin_creates_delegation(self):
        self.auth(self.deputy)
        response = self.client.post("/api/v1/delegations/", {}, format="json")
        self.assertEqual(response.status_code, 403)


class RegistrationTests(APITestBase):
    def test_bot_submits_and_admin_approves(self):
        payload = {"telegram_id": "5551", "full_name": "Madina", "phone": "+998901112233"}
        self.assertIn(self.client.post("/api/v1/registration-requests/", payload).status_code, {401, 403})
        response = self.client.post("/api/v1/registration-requests/", payload, HTTP_X_BOT_SECRET="bot-secret")
        self.assertEqual(response.status_code, 201, response.content)
        request_id = response.json()["id"]

        self.auth(self.admin)
        approved = self.client.post(
            f"/api/v1/registration-requests/{request_id}/approve/", {"employee": str(self.executor.pk)}, format="json"
        )
        self.assertEqual(approved.status_code, 200, approved.content)
        self.executor.refresh_from_db()
        self.assertEqual(self.executor.telegram_id, "5551")
        self.assertEqual(RegistrationRequest.objects.get(pk=request_id).status, "APPROVED")

    def _pending_request(self):
        return RegistrationRequest.objects.create(telegram_id="5552", full_name="Aziz", phone="+998901112244")

    def test_new_inactive_employee_is_activated_on_approval(self):
        self.auth(self.admin)
        created = self.client.post(
            "/api/v1/users/",
            {"full_name": "Aziz", "position": "Mutaxassis", "phone": "+998901112244", "active": False},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        employee = User.objects.get(pk=created.json()["id"])
        self.assertFalse(employee.is_active)

        url = f"/api/v1/registration-requests/{self._pending_request().pk}/approve/"
        approved = self.client.post(url, {"employee": str(employee.pk)}, format="json")
        self.assertEqual(approved.status_code, 200, approved.content)
        employee.refresh_from_db()
        self.assertTrue(employee.is_active)
        self.assertEqual(employee.telegram_id, "5552")

    def test_blocked_employee_cannot_activate_themselves_by_phone(self):
        self.executor.phone = "+998901112244"
        self.executor.set_access(active=False, blocked=True)
        self.executor.save()
        response = self.client.post(
            "/api/v1/auth/telegram/link/",
            {"telegram_id": "5552", "phone": "+998901112244"},
            HTTP_X_BOT_SECRET="bot-secret",
        )
        self.assertEqual(response.status_code, 403, response.content)
        self.executor.refresh_from_db()
        self.assertFalse(self.executor.is_active)
        self.assertIsNone(self.executor.telegram_id)

    def test_approve_unknown_employee_returns_clear_error(self):
        self.auth(self.admin)
        request = self._pending_request()
        response = self.client.post(
            f"/api/v1/registration-requests/{request.pk}/approve/", {"employee": str(request.pk)}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("Xodim topilmadi", response.json()["employee"][0])
        request.refresh_from_db()
        self.assertEqual(request.status, "PENDING")
