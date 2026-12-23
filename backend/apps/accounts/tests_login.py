import hashlib
import hmac
import json
import time
from importlib import import_module
from unittest import mock
from urllib.parse import urlencode

from django.apps import apps
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import override_settings
from django.utils import timezone

from apps.accounts.models import OtpCode, RegistrationRequest, User
from apps.accounts.phone import normalize_phone
from apps.accounts.sms import ConsoleSmsBackend, EskizSmsBackend
from apps.audit.models import AuditEntry
from apps.core.testing import APITestBase

BOT_TOKEN = "123456:TEST-TOKEN"


def sign_init_data(fields: dict, bot_token: str = BOT_TOKEN) -> str:
    check = "\n".join(f"{k}={fields[k]}" for k in sorted(fields))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    signed = dict(fields, hash=hmac.new(secret, check.encode(), hashlib.sha256).hexdigest())
    return urlencode(signed)


def init_data_for(telegram_id: int, auth_date: int | None = None, **extra) -> str:
    fields = {
        "auth_date": str(auth_date or int(time.time())),
        "query_id": "AAH-test",
        "user": json.dumps({"id": telegram_id, "first_name": "Test"}, separators=(",", ":")),
        **extra,
    }
    return sign_init_data(fields)


class PhoneTests(APITestBase):
    def test_normalize(self):
        for raw in ["+998 90 123 45 67", "998901234567", "90-123-45-67", "(90) 1234567"]:
            self.assertEqual(normalize_phone(raw), "+998901234567")
        with self.assertRaises(ValidationError):
            normalize_phone("+7 900 123 45 67")

    def test_user_phone_is_normalized_and_unique(self):
        self.executor.phone = "90 123 45 67"
        self.executor.save()
        self.assertEqual(self.executor.phone, "+998901234567")

        self.auth(self.admin)
        response = self.client.patch(
            f"/api/v1/users/{self.other_executor.pk}/", {"phone": "998901234567"}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("phone", response.json())


@override_settings(SMS_BACKEND="console", OTP_RESEND_SECONDS=60, OTP_MAX_ATTEMPTS=3, OTP_HOURLY_LIMIT=5)
class OtpLoginTests(APITestBase):
    PHONE = "+998901112233"

    def setUp(self):
        cache.clear()  # throttling state
        ConsoleSmsBackend.outbox.clear()
        self.executor.phone = self.PHONE
        self.executor.save()

    def request_code(self, phone=PHONE):
        return self.client.post("/api/v1/auth/otp/request/", {"phone": phone}, format="json")

    def last_code(self):
        phone, message = ConsoleSmsBackend.outbox[-1]
        return message.rsplit(" ", 1)[-1]

    def verify(self, code, phone=PHONE):
        return self.client.post("/api/v1/auth/otp/verify/", {"phone": phone, "code": code}, format="json")

    def test_full_flow_returns_jwt(self):
        response = self.request_code("90 111 22 33")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["phone"], "+998 90 *** ** 33")
        self.assertEqual(ConsoleSmsBackend.outbox[-1][0], self.PHONE)
        code = self.last_code()
        self.assertEqual(len(code), 6)
        self.assertNotIn(code, OtpCode.objects.get().code_hash)

        response = self.verify(code)
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertEqual(body["user"]["id"], str(self.executor.pk))
        me = self.client.get("/api/v1/auth/me/", HTTP_AUTHORIZATION=f"Bearer {body['access']}")
        self.assertEqual(me.status_code, 200)

        # A code works only once.
        self.assertEqual(self.verify(code).status_code, 401)

    def test_unknown_phone_gets_same_response_but_no_sms(self):
        known = self.request_code().json()
        unknown = self.request_code("+998935556677").json()
        self.assertEqual(known["detail"], unknown["detail"])
        self.assertEqual(len(ConsoleSmsBackend.outbox), 1)
        self.assertEqual(self.verify("000000", "+998935556677").status_code, 401)

    def test_blocked_user_gets_no_sms(self):
        self.executor.set_access(active=False, blocked=True)
        self.executor.save()
        self.assertEqual(self.request_code().status_code, 200)
        self.assertEqual(ConsoleSmsBackend.outbox, [])

    def test_waiting_user_is_activated_by_correct_code_only(self):
        self.executor.set_access(active=False)
        self.executor.save()
        self.request_code()
        code = self.last_code()
        self.assertEqual(self.verify("000000" if code != "000000" else "111111").status_code, 401)
        self.executor.refresh_from_db()
        self.assertFalse(self.executor.is_active)

        response = self.verify(code)
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()["user"]["active"])
        self.executor.refresh_from_db()
        self.assertTrue(self.executor.is_active)

    def test_user_blocked_after_code_was_sent_cannot_log_in(self):
        self.request_code()
        self.executor.set_access(active=False, blocked=True)
        self.executor.save()
        self.assertEqual(self.verify(self.last_code()).status_code, 401)
        self.executor.refresh_from_db()
        self.assertFalse(self.executor.is_active)

    def test_wrong_code_and_attempt_limit(self):
        self.request_code()
        code = self.last_code()
        wrong = "000000" if code != "000000" else "111111"
        for _ in range(3):
            self.assertEqual(self.verify(wrong).json()["code"], "invalid_code")
        response = self.verify(code)
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "too_many_attempts")

    def test_resend_cooldown(self):
        self.assertEqual(self.request_code().status_code, 200)
        self.assertEqual(self.request_code().status_code, 429)

    def test_new_code_invalidates_previous(self):
        self.request_code()
        first = self.last_code()
        OtpCode.objects.update(created_at=OtpCode.objects.get().created_at.replace(year=2020))
        self.request_code()
        second = self.last_code()
        if first != second:
            self.assertEqual(self.verify(first).status_code, 401)
        self.assertEqual(self.verify(second).status_code, 200)

    def test_invalid_phone_format(self):
        self.assertEqual(self.request_code("12345").status_code, 400)


@override_settings(TELEGRAM_BOT_TOKEN=BOT_TOKEN, TELEGRAM_INIT_DATA_MAX_AGE=3600)
class TelegramLoginTests(APITestBase):
    def setUp(self):
        cache.clear()
        self.executor.telegram_id = "424242"
        self.executor.phone = "+998901112233"
        self.executor.save()

    def login(self, init_data):
        return self.client.post("/api/v1/auth/telegram/", {"init_data": init_data}, format="json")

    def test_valid_init_data_logs_in_linked_user(self):
        response = self.login(init_data_for(424242))
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["user"]["id"], str(self.executor.pk))

    def test_signature_field_is_part_of_check_string(self):
        response = self.login(init_data_for(424242, signature="abc"))
        self.assertEqual(response.status_code, 200, response.content)

    def test_tampered_init_data_rejected(self):
        data = init_data_for(424242).replace("424242", "111111")
        response = self.login(data)
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "invalid_init_data")

    def test_other_bot_token_rejected(self):
        fields = {"auth_date": str(int(time.time())), "user": json.dumps({"id": 424242})}
        self.assertEqual(self.login(sign_init_data(fields, "999:OTHER")).status_code, 401)

    def test_expired_init_data_rejected(self):
        self.assertEqual(self.login(init_data_for(424242, auth_date=int(time.time()) - 7200)).status_code, 401)

    def test_unlinked_account(self):
        response = self.login(init_data_for(777))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["code"], "telegram_not_linked")

    def test_bot_links_by_phone_then_login_works(self):
        url = "/api/v1/auth/telegram/link/"
        payload = {"telegram_id": "777", "phone": "+998 90 111 22 33"}
        self.assertIn(self.client.post(url, payload, format="json").status_code, {401, 403})

        # executor already linked to another Telegram account -> conflict
        response = self.client.post(url, payload, format="json", HTTP_X_BOT_SECRET="bot-secret")
        self.assertEqual(response.status_code, 409)

        self.executor.telegram_id = None
        self.executor.save()
        response = self.client.post(url, payload, format="json", HTTP_X_BOT_SECRET="bot-secret")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(self.login(init_data_for(777)).status_code, 200)

        unknown = {"telegram_id": "778", "phone": "+998935556677"}
        self.assertEqual(self.client.post(url, unknown, format="json", HTTP_X_BOT_SECRET="bot-secret").status_code, 404)

    def test_sharing_phone_activates_waiting_employee_and_closes_request(self):
        self.executor.telegram_id = None
        self.executor.set_access(active=False)
        self.executor.save()
        request = RegistrationRequest.objects.create(telegram_id="777", full_name="X", phone=self.executor.phone)
        response = self.client.post(
            "/api/v1/auth/telegram/link/",
            {"telegram_id": "777", "phone": self.executor.phone},
            format="json",
            HTTP_X_BOT_SECRET="bot-secret",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertTrue(response.json()["active"])
        request.refresh_from_db()
        self.assertEqual((request.status, request.employee_id), ("APPROVED", self.executor.pk))
        self.assertEqual(self.login(init_data_for(777)).status_code, 200)

    def test_mini_app_activates_waiting_but_not_blocked(self):
        self.executor.set_access(active=False)
        self.executor.save()
        self.assertEqual(self.login(init_data_for(424242)).status_code, 200)
        self.executor.refresh_from_db()
        self.assertTrue(self.executor.is_active)

        self.executor.set_access(active=False, blocked=True)
        self.executor.save()
        response = self.login(init_data_for(424242))
        self.assertEqual((response.status_code, response.json()["code"]), (403, "inactive"))

    @override_settings(TELEGRAM_BOT_TOKEN="")
    def test_missing_bot_token(self):
        self.assertEqual(self.login(init_data_for(424242)).status_code, 401)


@override_settings(ESKIZ_EMAIL="a@b.uz", ESKIZ_PASSWORD="secret", ESKIZ_FROM="4546", ESKIZ_CALLBACK_URL="")
class EskizBackendTests(APITestBase):
    def setUp(self):
        cache.clear()

    def test_login_then_send(self):
        backend = EskizSmsBackend()
        calls = []

        def fake_request(path, data, token=None):
            calls.append((path, data, token))
            if path == "/auth/login":
                return {"message": "token_generated", "data": {"token": "tok"}}
            return {"id": "1", "status": "waiting"}

        with mock.patch.object(backend, "_request", side_effect=fake_request):
            backend.send("+998901112233", "kod: 1234")
            backend.send("+998901112233", "kod: 5678")

        self.assertEqual(calls[0][0], "/auth/login")
        self.assertEqual(
            calls[1],
            ("/message/sms/send", {"mobile_phone": "998901112233", "message": "kod: 1234", "from": "4546"}, "tok"),
        )
        self.assertEqual(len([c for c in calls if c[0] == "/auth/login"]), 1)  # token cached

    def test_relogin_on_401(self):
        backend = EskizSmsBackend()
        cache.set(EskizSmsBackend.TOKEN_CACHE_KEY, "old")
        calls = []

        def fake_request(path, data, token=None):
            calls.append((path, token))
            if path == "/auth/login":
                return {"data": {"token": "new"}}
            if token == "old":
                raise PermissionError
            return {}

        with mock.patch.object(backend, "_request", side_effect=fake_request):
            backend.send("+998901112233", "x")
        self.assertEqual(calls, [("/message/sms/send", "old"), ("/auth/login", None), ("/message/sms/send", "new")])


class DeactivatedAtMigrationTests(APITestBase):
    def test_only_never_activated_employees_keep_waiting(self):
        User.objects.update(is_active=False)
        User.objects.filter(pk=self.deputy.pk).update(last_login=timezone.now())
        User.objects.filter(pk=self.final.pk).update(telegram_id="1")
        AuditEntry.objects.create(actor_name="a", action="Xodim faolsizlantirildi", reference=str(self.mayor.pk))
        User.objects.filter(pk=self.admin.pk).update(is_active=True)

        import_module("apps.accounts.migrations.0004_user_deactivated_at").mark_blocked(apps, None)

        blocked = set(User.objects.filter(deactivated_at__isnull=False).values_list("pk", flat=True))
        self.assertEqual(blocked, {self.deputy.pk, self.final.pk, self.mayor.pk})
