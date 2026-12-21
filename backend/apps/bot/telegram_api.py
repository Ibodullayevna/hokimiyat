"""Minimal Telegram Bot API client used by the backend for outgoing messages.

Incoming updates are handled by the separate bot service (``/bot``); the backend only
sends: new tasks to groups and personal notifications to linked employees.
"""

import json
import logging
import threading
import urllib.error
import urllib.request

from django.conf import settings
from django.db import close_old_connections

logger = logging.getLogger(__name__)

TIMEOUT = 10


class TelegramError(Exception):
    def __init__(self, message: str, code: int | None = None):
        super().__init__(message)
        self.code = code


def enabled() -> bool:
    return bool(settings.TELEGRAM_BOT_TOKEN) and settings.TELEGRAM_NOTIFICATIONS_ENABLED


def call(method: str, payload: dict) -> dict:
    """POST ``payload`` as JSON to ``method``; returns ``result`` or raises :class:`TelegramError`."""
    url = f"{settings.TELEGRAM_API_BASE.rstrip('/')}/bot{settings.TELEGRAM_BOT_TOKEN}/{method}"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode(),
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:  # noqa: S310 (fixed https URL)
            data = json.loads(response.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        try:
            data = json.loads(exc.read().decode() or "{}")
        except ValueError:
            data = {}
        raise TelegramError(data.get("description") or str(exc), exc.code) from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise TelegramError(str(exc)) from exc
    if not data.get("ok"):
        raise TelegramError(data.get("description") or "Telegram xatosi", data.get("error_code"))
    return data.get("result") or {}


def run_later(fn, *args) -> None:
    """Run ``fn`` in a background thread (or inline when TELEGRAM_SEND_ASYNC is off)."""

    def runner():
        try:
            fn(*args)
        except Exception:  # noqa: BLE001 — a failed notification must never break the workflow
            logger.exception("Telegram yuborishda xato")
        finally:
            if settings.TELEGRAM_SEND_ASYNC:
                close_old_connections()

    if settings.TELEGRAM_SEND_ASYNC:
        threading.Thread(target=runner, daemon=True).start()
    else:
        runner()


# ---------------------------------------------------------------------------
# Links and keyboards
# ---------------------------------------------------------------------------
def task_deep_link(task_id) -> str | None:
    """Link that opens the task in the Mini App. Works in groups (unlike ``web_app`` buttons)."""
    bot = settings.TELEGRAM_BOT_USERNAME
    if not bot:
        return None
    if settings.TELEGRAM_MINIAPP_SHORT_NAME:
        return f"https://t.me/{bot}/{settings.TELEGRAM_MINIAPP_SHORT_NAME}?startapp=task_{task_id}"
    return f"https://t.me/{bot}?start=task_{task_id}"


def task_webapp_url(task_id) -> str | None:
    base = settings.TELEGRAM_WEBAPP_URL
    if not base.startswith("https://"):
        return None
    return f"{base}/tasks/{task_id}"


def private_task_button(task_id, text: str = "📱 Topshiriqni ochish") -> dict | None:
    """Inline button for a private chat: opens the Mini App directly when possible."""
    url = task_webapp_url(task_id)
    if url:
        return {"text": text, "web_app": {"url": url}}
    link = task_deep_link(task_id)
    return {"text": text, "url": link} if link else None


def group_task_button(task_id, text: str) -> dict | None:
    link = task_deep_link(task_id)
    return {"text": text, "url": link} if link else None


def keyboard(*buttons: dict | None) -> dict | None:
    rows = [[button] for button in buttons if button]
    return {"inline_keyboard": rows} if rows else None
