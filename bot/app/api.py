"""Client for the Django API's bot endpoints (authenticated with the X-Bot-Secret header)."""

import logging
from typing import Any

import aiohttp

logger = logging.getLogger(__name__)


class ApiError(Exception):
    def __init__(self, status: int, message: str, code: str | None = None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.code = code


def error_message(body: Any) -> str:
    """First human-readable message from a DRF error body."""
    if isinstance(body, str):
        return body
    if isinstance(body, list):
        return error_message(body[0]) if body else "Xatolik yuz berdi."
    if isinstance(body, dict):
        if "detail" in body:
            return error_message(body["detail"])
        for value in body.values():
            return error_message(value)
    return "Xatolik yuz berdi."


def _add_message(form: aiohttp.FormData, message: dict) -> None:
    """Telegram message data (id, album, caption, time) sent along with a file."""
    for key, value in message.items():
        if value:
            form.add_field(key, str(value))


class BackendApi:
    def __init__(self, base_url: str, secret: str):
        self.base_url = base_url
        self.secret = secret
        self._session: aiohttp.ClientSession | None = None

    @property
    def session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                headers={
                    "X-Bot-Secret": self.secret,
                    "Accept": "application/json",
                    # Internal http://backend:8000 call: tell Django (behind TLS in production)
                    # not to redirect it to https.
                    "X-Forwarded-Proto": "https",
                },
                timeout=aiohttp.ClientTimeout(total=120),
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def _request(self, method: str, path: str, **kwargs) -> Any:
        url = f"{self.base_url}/{path.lstrip('/')}"
        try:
            async with self.session.request(method, url, **kwargs) as response:
                if response.status == 204:
                    return None
                try:
                    body = await response.json(content_type=None)
                except ValueError:
                    body = {"detail": (await response.text())[:300]}
                if response.status >= 400:
                    code = body.get("code") if isinstance(body, dict) else None
                    raise ApiError(response.status, error_message(body), code)
                return body
        except aiohttp.ClientError as exc:
            logger.warning("Backend bilan aloqa yo'q: %s %s: %s", method, url, exc)
            raise ApiError(503, "Server bilan aloqa yo'q. Birozdan so'ng qayta urinib ko'ring.") from exc

    # --- users -------------------------------------------------------------
    async def user(self, telegram_id: int) -> dict:
        return await self._request("GET", f"bot/users/{telegram_id}/")

    async def link_phone(self, telegram_id: int, phone: str) -> dict:
        return await self._request(
            "POST", "auth/telegram/link/", json={"telegram_id": str(telegram_id), "phone": phone}
        )

    async def registration_request(self, telegram_id: int, full_name: str, phone: str) -> dict:
        return await self._request(
            "POST",
            "registration-requests/",
            json={"telegram_id": str(telegram_id), "full_name": full_name, "phone": phone},
        )

    async def task_options(self, telegram_id: int) -> dict:
        return await self._request("GET", f"bot/users/{telegram_id}/task-options/")

    async def create_task(self, **payload) -> dict:
        return await self._request("POST", "bot/tasks/", json=payload)

    # --- groups ------------------------------------------------------------
    async def sync_group(self, chat_id: int, title: str, event: str) -> dict | None:
        return await self._request(
            "POST", "bot/groups/sync/", json={"chat_id": str(chat_id), "title": title, "event": event}
        )

    async def sync_member(self, chat_id: int, telegram_id: int, full_name: str, username: str, active: bool) -> dict:
        return await self._request(
            "POST",
            "bot/groups/members/",
            json={
                "chat_id": str(chat_id),
                "telegram_id": str(telegram_id),
                "full_name": full_name,
                "username": username or "",
                "active": active,
            },
        )

    async def upload_to_task(
        self,
        *,
        chat_id: int,
        sender_id: int,
        sender_name: str,
        filename: str,
        content: bytes,
        content_type: str,
        message: dict,
        reply_to_message_id: int | None = None,
        task_number: str = "",
    ) -> dict:
        form = aiohttp.FormData()
        _add_message(form, message)
        form.add_field("chat_id", str(chat_id))
        form.add_field("sender_telegram_id", str(sender_id))
        form.add_field("sender_name", sender_name)
        form.add_field("task_number", task_number)
        if reply_to_message_id:
            form.add_field("reply_to_message_id", str(reply_to_message_id))
        form.add_field("file", content, filename=filename, content_type=content_type)
        return await self._request("POST", "bot/groups/upload/", data=form)

    async def send_to_inbox(
        self,
        *,
        chat_id: int,
        sender_id: int,
        sender_name: str,
        filename: str,
        content: bytes,
        content_type: str,
        message: dict,
    ) -> dict:
        form = aiohttp.FormData()
        _add_message(form, message)
        form.add_field("group_telegram_id", str(chat_id))
        form.add_field("sender_telegram_id", str(sender_id))
        form.add_field("sender_name", sender_name)
        form.add_field("file", content, filename=filename, content_type=content_type)
        return await self._request("POST", "inbox/receive/", data=form)

    async def route(self, chat_id: int, telegram_id: int, has_hint: bool) -> dict:
        """What to do with a file: ``intake`` (monitored group), ``legacy`` or ``link`` (unknown sender)."""
        return await self._request(
            "POST",
            "bot/groups/route/",
            json={"chat_id": str(chat_id), "telegram_id": str(telegram_id), "has_hint": has_hint},
        )

    async def intake(
        self,
        *,
        chat_id: int,
        sender_id: int,
        sender_name: str,
        filename: str,
        content: bytes,
        content_type: str,
        message: dict,
        reply_to_message_id: int | None = None,
        task_number: str = "",
    ) -> dict:
        form = aiohttp.FormData()
        _add_message(form, message)
        form.add_field("chat_id", str(chat_id))
        form.add_field("sender_telegram_id", str(sender_id))
        form.add_field("sender_name", sender_name)
        form.add_field("task_number", task_number)
        if reply_to_message_id:
            form.add_field("reply_to_message_id", str(reply_to_message_id))
        form.add_field("file", content, filename=filename, content_type=content_type)
        return await self._request("POST", "bot/groups/intake/", data=form)

    async def confirm(self, chat_id: int, telegram_id: int, kind: str, intake: int, task: int) -> dict:
        return await self._request(
            "POST",
            "bot/groups/confirm/",
            json={
                "chat_id": str(chat_id),
                "telegram_id": str(telegram_id),
                "kind": kind,
                "intake": intake,
                "task": task,
            },
        )

    async def rating(self, chat_id: int, telegram_id: int) -> dict:
        return await self._request(
            "POST", "bot/groups/rating/", json={"chat_id": str(chat_id), "telegram_id": str(telegram_id)}
        )

    async def group_text(self, **payload) -> dict:
        return await self._request("POST", "bot/groups/text/", json=payload)

    async def open_tasks(self, chat_id: int) -> list[dict]:
        return await self._request("POST", "bot/groups/open-tasks/", json={"chat_id": str(chat_id)})

    async def link_files(self, chat_id: int, message_id: int, telegram_id: int, task_id: str) -> dict:
        return await self._request(
            "POST",
            "bot/groups/link/",
            json={
                "chat_id": str(chat_id),
                "message_id": message_id,
                "telegram_id": str(telegram_id),
                "task": task_id,
            },
        )

    async def submit_report(self, chat_id: int, telegram_id: int, full_name: str, task_id: str) -> dict:
        return await self._request(
            "POST",
            "bot/groups/submit/",
            json={
                "chat_id": str(chat_id),
                "telegram_id": str(telegram_id),
                "full_name": full_name,
                "task": task_id,
            },
        )
