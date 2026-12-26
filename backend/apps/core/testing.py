"""Shared fixtures for API tests."""

import shutil
import tempfile
from datetime import timedelta

from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from apps.accounts.models import User
from apps.core.permissions import Role
from apps.organization.models import Direction, Mahalla, TelegramGroup

PASSWORD = "S3cure-Pass-2026"


@override_settings(TELEGRAM_BOT_SECRET="bot-secret")
class APITestBase(APITestCase):
    @classmethod
    def setUpClass(cls):
        # One folder per class, so that parallel test processes do not delete each other's files.
        media = tempfile.mkdtemp(prefix="hokimiyat-test-media-")
        cls.addClassCleanup(shutil.rmtree, media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        cls.addClassCleanup(override.disable)
        super().setUpClass()

    @classmethod
    def setUpTestData(cls):
        cls.finance = Direction.objects.create(code="finance", name="Moliya")
        cls.social = Direction.objects.create(code="social", name="Ijtimoiy soha")
        cls.mahalla = Mahalla.objects.create(name="Navbahor")
        cls.group = TelegramGroup.objects.create(
            name="Moliya guruhi", telegram_id="-1001", direction=cls.finance, status=TelegramGroup.Status.ACTIVE
        )

        def make(username, role, direction=None, **extra):
            user = User.objects.create_user(
                username=username,
                password=PASSWORD,
                full_name=username.title(),
                role=role,
                direction=direction,
                **extra,
            )
            return user

        cls.admin = make("admin", Role.ADMIN)
        cls.mayor = make("mayor", Role.MAYOR)
        cls.final = make("final", Role.FINAL_SIGNER)
        cls.deputy = make("deputy", Role.DEPUTY, cls.finance)
        cls.other_deputy = make("deputy2", Role.DEPUTY, cls.social)
        cls.executor = make("executor", Role.EXECUTOR, cls.finance, mahalla=cls.mahalla)
        cls.other_executor = make("executor2", Role.EXECUTOR, cls.social)
        cls.finance.deputy = cls.deputy
        cls.finance.save()

    def auth(self, user):
        self.client.force_authenticate(user)
        return self.client

    def create_task(self, requirement="DOCUMENT", by=None, executor=None, direction=None, days=3):
        direction = direction or self.finance
        self.auth(by or self.mayor)
        response = self.client.post(
            "/api/v1/tasks/",
            {
                "title": "Hisobot tayyorlash",
                "description": "Oylik hisobot",
                "direction": str(direction.pk),
                "executor": str((executor or self.executor).pk),
                "group": str(self.group.pk) if direction == self.finance else None,
                "due_at": (timezone.now() + timedelta(days=days)).isoformat(),
                "requirement": requirement,
            },
            format="json",
        )
        assert response.status_code == 201, response.content
        return response.json()
