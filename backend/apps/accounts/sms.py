"""SMS delivery backends: ``console`` (development) and ``eskiz`` (https://eskiz.uz)."""

import json
import logging
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)


class SmsDeliveryError(Exception):
    pass


class ConsoleSmsBackend:
    """Writes messages to the log instead of sending them (DEBUG / tests)."""

    outbox: list[tuple[str, str]] = []

    def send(self, phone: str, message: str) -> None:
        self.outbox.append((phone, message))
        logger.warning("SMS (console) to %s: %s", phone, message)


class EskizSmsBackend:
    """Eskiz.uz SMS gateway client.

    API: ``POST {base}/auth/login`` (email, password) → ``data.token``;
    ``POST {base}/message/sms/send`` (mobile_phone, message, from[, callback_url]) with Bearer token.
    The token lives ~30 days; it is cached and re-obtained on a 401.
    """

    TOKEN_CACHE_KEY = "eskiz:token"
    TIMEOUT = 10

    def __init__(self):
        self.base_url = settings.ESKIZ_BASE_URL.rstrip("/")
        self.email = settings.ESKIZ_EMAIL
        self.password = settings.ESKIZ_PASSWORD
        self.sender = settings.ESKIZ_FROM
        self.callback_url = settings.ESKIZ_CALLBACK_URL
        if not self.email or not self.password:
            raise SmsDeliveryError("ESKIZ_EMAIL va ESKIZ_PASSWORD sozlanmagan.")

    def _request(self, path: str, data: dict, token: str | None = None) -> dict:
        body = urllib.parse.urlencode(data).encode()
        request = urllib.request.Request(f"{self.base_url}{path}", data=body, method="POST")
        request.add_header("Accept", "application/json")
        if token:
            request.add_header("Authorization", f"Bearer {token}")
        try:
            with urllib.request.urlopen(request, timeout=self.TIMEOUT) as response:  # noqa: S310 (fixed https URL)
                return json.loads(response.read().decode() or "{}")
        except urllib.error.HTTPError as exc:
            if exc.code == 401:
                raise PermissionError from exc
            detail = exc.read().decode(errors="replace")[:300]
            raise SmsDeliveryError(f"Eskiz HTTP {exc.code}: {detail}") from exc
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            raise SmsDeliveryError(f"Eskiz bilan aloqa xatosi: {exc}") from exc

    def _login(self) -> str:
        try:
            payload = self._request("/auth/login", {"email": self.email, "password": self.password})
        except PermissionError as exc:
            raise SmsDeliveryError("Eskiz login yoki paroli noto'g'ri.") from exc
        token = (payload.get("data") or {}).get("token")
        if not token:
            raise SmsDeliveryError("Eskiz token qaytarmadi.")
        cache.set(self.TOKEN_CACHE_KEY, token, timeout=25 * 24 * 3600)
        return token

    def send(self, phone: str, message: str) -> None:
        data = {"mobile_phone": phone.lstrip("+"), "message": message, "from": self.sender}
        if self.callback_url:
            data["callback_url"] = self.callback_url
        token = cache.get(self.TOKEN_CACHE_KEY) or self._login()
        try:
            self._request("/message/sms/send", data, token)
        except PermissionError:
            try:
                self._request("/message/sms/send", data, self._login())
            except PermissionError as exc:
                raise SmsDeliveryError("Eskiz tokeni rad etildi.") from exc


BACKENDS = {"console": ConsoleSmsBackend, "eskiz": EskizSmsBackend}


def get_sms_backend():
    try:
        return BACKENDS[settings.SMS_BACKEND]()
    except KeyError as exc:
        raise SmsDeliveryError(f"Noma'lum SMS_BACKEND: {settings.SMS_BACKEND}") from exc
