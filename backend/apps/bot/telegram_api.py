"""Minimal Telegram Bot API client used by the backend for outgoing messages.

Incoming updates are handled by the separate bot service (``/bot``); the backend only
sends: new tasks to groups and personal notifications to linked employees.
"""

import http.client
import json
import logging
import threading
import urllib.error
import urllib.request
import uuid

from django.conf import settings
from django.db import close_old_connections

logger = logging.getLogger(__name__)

TIMEOUT = 10


class TelegramError(Exception):
    """``ambiguous``: the request was sent but the answer was lost, so it may have worked."""

    def __init__(self, message: str, code: int | None = None, *, ambiguous=False, retry_after: int | None = None):
        super().__init__(message)
        self.code = code
        self.ambiguous = ambiguous
        self.retry_after = retry_after


def enabled() -> bool:
    return bool(settings.TELEGRAM_BOT_TOKEN) and settings.TELEGRAM_NOTIFICATIONS_ENABLED


def call(method: str, payload: dict) -> dict:
    """POST ``payload`` as JSON to ``method``; returns ``result`` or raises :class:`TelegramError`."""
    return _post(method, json.dumps(payload).encode(), "application/json", TIMEOUT)


def send_document(chat_id, filename: str, content: bytes, fields: dict) -> dict:
    """Upload a file to a chat (multipart/form-data)."""
    boundary = uuid.uuid4().hex
    body = b""
    for name, value in {"chat_id": chat_id, **fields}.items():
        text = value if isinstance(value, str) else json.dumps(value)
        body += f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{text}\r\n'.encode()
    safe = filename.replace('"', "'").replace("\r", " ").replace("\n", " ")
    body += (
        f'--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="{safe}"\r\n'
        "Content-Type: application/octet-stream\r\n\r\n"
    ).encode()
    body += content + f"\r\n--{boundary}--\r\n".encode()
    return _post("sendDocument", body, f"multipart/form-data; boundary={boundary}", TIMEOUT * 6)


def _post(method: str, body: bytes, content_type: str, timeout: int) -> dict:
    url = f"{settings.TELEGRAM_API_BASE.rstrip('/')}/bot{settings.TELEGRAM_BOT_TOKEN}/{method}"
    request = urllib.request.Request(url, data=body, method="POST", headers={"Content-Type": content_type})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 (fixed https URL)
            data = json.loads(response.read().decode() or "{}")
    except urllib.error.HTTPError as exc:
        try:
            data = json.loads(exc.read().decode() or "{}")
        except ValueError:
            data = {}
        retry_after = (data.get("parameters") or {}).get("retry_after")
        raise TelegramError(data.get("description") or str(exc), exc.code, retry_after=retry_after) from exc
    except urllib.error.URLError as exc:  # no connection: nothing was delivered
        raise TelegramError(str(exc)) from exc
    except (OSError, http.client.HTTPException, ValueError) as exc:
        raise TelegramError(str(exc) or type(exc).__name__, ambiguous=True) from exc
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


def submit_button(task_id) -> dict:
    """Handled by the bot service: sends the collected files for review."""
    return {"text": "📤 Hisobotni yuborish", "callback_data": f"rep:{task_id}"}


def group_task_button(task_id, text: str) -> dict | None:
    link = task_deep_link(task_id)
    return {"text": text, "url": link} if link else None


def keyboard(*buttons: dict | None) -> dict | None:
    rows = [[button] for button in buttons if button]
    return {"inline_keyboard": rows} if rows else None
