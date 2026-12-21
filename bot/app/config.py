"""Bot settings, read from the environment (see /.env.example and docs/TELEGRAM_BOT.md)."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Config:
    token: str
    bot_secret: str
    backend_url: str
    webapp_url: str
    miniapp_short_name: str
    member_cache_seconds: int

    @property
    def webapp_enabled(self) -> bool:
        """Telegram only opens Mini Apps over HTTPS."""
        return self.webapp_url.startswith("https://")


class NotConfigured(Exception):
    pass


def load_config() -> Config:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    secret = os.environ.get("TELEGRAM_BOT_SECRET", "").strip()
    if not token:
        raise NotConfigured("TELEGRAM_BOT_TOKEN sozlanmagan.")
    if not secret:
        raise NotConfigured("TELEGRAM_BOT_SECRET sozlanmagan (backend bilan bir xil bo'lishi kerak).")
    return Config(
        token=token,
        bot_secret=secret,
        backend_url=os.environ.get("BACKEND_URL", "http://backend:8000/api/v1").rstrip("/"),
        webapp_url=os.environ.get("TELEGRAM_WEBAPP_URL", "").rstrip("/"),
        miniapp_short_name=os.environ.get("TELEGRAM_MINIAPP_SHORT_NAME", "").strip(),
        member_cache_seconds=int(os.environ.get("BOT_MEMBER_CACHE_SECONDS", "3600")),
    )
