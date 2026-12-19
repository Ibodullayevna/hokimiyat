from datetime import date, datetime, timedelta

from django.utils import timezone


def next_working_day(start: datetime | None = None) -> datetime:
    """Return the same time on the next working day (respects platform settings)."""
    from .models import PlatformSettings

    settings = PlatformSettings.load()
    working_days = set(settings.working_days or [1, 2, 3, 4, 5])
    holidays = {str(day) for day in settings.holidays or []}

    current = start or timezone.now()
    for _ in range(366):
        current = current + timedelta(days=1)
        local: date = timezone.localtime(current).date()
        if local.isoweekday() in working_days and local.isoformat() not in holidays:
            return current
    return current
