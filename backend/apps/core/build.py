"""Version and build metadata of the running server."""

import os
from datetime import datetime

from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime

_PROCESS_STARTED = timezone.now()


def _read(name: str) -> str:
    try:
        return (settings.BASE_DIR / name).read_text().strip()
    except OSError:
        return ""


def app_version() -> str:
    return _read("VERSION") or "dev"


def commit() -> str:
    return os.environ.get("GIT_COMMIT", "").strip()[:64]


def built_at() -> datetime | None:
    """When the Docker image was built (the Dockerfile writes BUILD_TIME)."""
    return parse_datetime(_read("BUILD_TIME") or "-")


def started_at() -> datetime:
    """Container start; falls back to this process outside Docker."""
    return parse_datetime(os.environ.get("APP_STARTED_AT") or "-") or _PROCESS_STARTED
