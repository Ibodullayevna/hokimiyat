"""Telegram Mini App ``initData`` validation.

https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
secret_key = HMAC_SHA256(key="WebAppData", msg=bot_token)
hash       = hex(HMAC_SHA256(key=secret_key, msg=data_check_string))
where data_check_string is every received field except ``hash``, sorted by key,
formatted as ``key=value`` and joined with ``\\n``.
"""

import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl


class InitDataError(Exception):
    pass


def validate_init_data(init_data: str, bot_token: str, max_age: int) -> dict:
    if not bot_token:
        raise InitDataError("TELEGRAM_BOT_TOKEN sozlanmagan.")
    try:
        pairs = parse_qsl(init_data or "", keep_blank_values=True, strict_parsing=True)
    except ValueError as exc:
        raise InitDataError("initData formati noto'g'ri.") from exc

    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise InitDataError("initData formati noto'g'ri.")
    received_hash = fields.pop("hash", "")
    if not received_hash:
        raise InitDataError("initData imzosi yo'q.")

    data_check_string = "\n".join(f"{key}={fields[key]}" for key in sorted(fields))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received_hash):
        raise InitDataError("initData imzosi noto'g'ri.")

    try:
        auth_date = int(fields.get("auth_date", "0"))
    except ValueError as exc:
        raise InitDataError("auth_date noto'g'ri.") from exc
    now = int(time.time())
    if auth_date <= 0 or now - auth_date > max_age or auth_date - now > 60:
        raise InitDataError("initData muddati o'tgan. Mini ilovani qayta oching.")

    try:
        user = json.loads(fields.get("user", ""))
    except json.JSONDecodeError as exc:
        raise InitDataError("initData ichida foydalanuvchi yo'q.") from exc
    if not isinstance(user, dict) or "id" not in user:
        raise InitDataError("initData ichida foydalanuvchi yo'q.")
    fields["user"] = user
    return fields
