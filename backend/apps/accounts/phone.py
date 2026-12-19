"""Uzbek phone number normalisation. Canonical form: ``+998XXXXXXXXX``."""

import re

from django.core.exceptions import ValidationError

_DIGITS = re.compile(r"\D+")


def normalize_phone(value: str) -> str:
    digits = _DIGITS.sub("", value or "")
    if len(digits) == 9:
        digits = "998" + digits
    if len(digits) != 12 or not digits.startswith("998"):
        raise ValidationError("Telefon raqami +998XXXXXXXXX formatida bo'lishi kerak.")
    return "+" + digits


def mask_phone(phone: str) -> str:
    """+998901234567 -> +998 90 *** ** 67"""
    if len(phone) != 13:
        return phone
    return f"{phone[:4]} {phone[4:6]} *** ** {phone[-2:]}"
