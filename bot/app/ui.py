"""Texts, keyboards and small parsing helpers (no network calls — easy to test)."""

import html
import re
from datetime import datetime

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

from .config import Config

TASK_NUMBER_RE = re.compile(r"\bT-\d{5,}\b", re.IGNORECASE)
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")

BTN_TASKS = "📋 Topshiriqlarim"
BTN_NOTIFICATIONS = "🔔 Bildirishnomalar"
BTN_PROFILE = "👤 Profil"
BTN_HELP = "❓ Yordam"
BTN_CONTACT = "📱 Telefon raqamni yuborish"

STATUS_ICONS = {
    "NEW": "🆕",
    "IN_PROGRESS": "🛠",
    "DEPUTY_REVIEW": "✍️",
    "FINAL_REVIEW": "🖋",
    "COMPLETED": "✅",
    "RETURNED": "↩️",
    "CANCELLED": "🚫",
}


def e(value) -> str:
    return html.escape(str(value or ""), quote=False)


def parse_start_payload(payload: str | None) -> str | None:
    """``task_<uuid>`` → task id."""
    if payload and payload.startswith("task_"):
        task_id = payload.removeprefix("task_").lower()
        if UUID_RE.match(task_id):
            return task_id
    return None


def find_task_number(text: str | None) -> str:
    match = TASK_NUMBER_RE.search(text or "")
    return match.group(0).upper() if match else ""


def display_name(user) -> str:
    name = " ".join(part for part in [user.first_name, user.last_name] if part).strip()
    return name or (f"@{user.username}" if user.username else str(user.id))


def format_due(value: str) -> str:
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%d.%m.%Y %H:%M")
    except (ValueError, AttributeError):
        return str(value)


# ---------------------------------------------------------------------------
# Mini App URLs and buttons
# ---------------------------------------------------------------------------
def app_url(config: Config, path: str = "") -> str | None:
    if not config.webapp_enabled:
        return None
    return f"{config.webapp_url}/{path.lstrip('/')}" if path else config.webapp_url


def app_button(config: Config, text: str, path: str = "") -> InlineKeyboardButton | None:
    url = app_url(config, path)
    return InlineKeyboardButton(text=text, web_app=WebAppInfo(url=url)) if url else None


def inline(*rows: list[InlineKeyboardButton | None]) -> InlineKeyboardMarkup | None:
    cleaned = [[button for button in row if button] for row in rows]
    cleaned = [row for row in cleaned if row]
    return InlineKeyboardMarkup(inline_keyboard=cleaned) if cleaned else None


def main_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_TASKS), KeyboardButton(text=BTN_NOTIFICATIONS)],
            [KeyboardButton(text=BTN_PROFILE), KeyboardButton(text=BTN_HELP)],
        ],
        resize_keyboard=True,
        is_persistent=True,
    )


def contact_menu() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=BTN_CONTACT, request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


# ---------------------------------------------------------------------------
# Texts
# ---------------------------------------------------------------------------
WELCOME_UNLINKED = (
    "Assalomu alaykum! Bu <b>Qorako'l tuman hokimligi</b> topshiriqlar boti.\n\n"
    "Tizimdan foydalanish uchun pastdagi tugma orqali <b>telefon raqamingizni</b> yuboring. "
    "Raqam xodimlar ro'yxatidagi raqam bilan bir xil bo'lishi kerak."
)

HELP_TEXT = (
    "<b>Bot imkoniyatlari</b>\n\n"
    f"{BTN_TASKS} — faol topshiriqlaringiz, har birini ilovada ochish\n"
    f"{BTN_NOTIFICATIONS} — o'qilmagan bildirishnomalar\n"
    f"{BTN_PROFILE} — profilingiz\n\n"
    "<b>Ilovada</b>: topshiriqni qabul qilish, rasm/hujjat yuklash, jonli kamera fotosi, hisobot topshirish "
    "va muddat uzaytirishni so'rash.\n\n"
    "<b>Guruhda</b>: bot yuborgan topshiriq xabariga <b>javob (reply)</b> qilib rasm yoki hujjat yuboring — "
    "u topshiriqqa biriktiriladi. Yoki izohga topshiriq raqamini yozing (masalan, <code>T-00012</code>)."
)


def welcome_linked(user: dict) -> str:
    return (
        f"Assalomu alaykum, <b>{e(user['full_name'])}</b>!\n"
        f"Lavozim: {e(user.get('role'))}\n\n"
        "Topshiriqlarni ko'rish va bajarish uchun pastdagi menyu yoki ilova tugmasidan foydalaning."
    )


def tasks_text(user: dict) -> str:
    tasks = user.get("tasks") or []
    if not tasks:
        return "Sizda faol topshiriqlar yo'q. 🎉"
    lines = [f"<b>Faol topshiriqlar ({len(tasks)})</b>", ""]
    for task in tasks:
        icon = STATUS_ICONS.get(task["status"], "•")
        overdue = " ⚠️ <b>muddati o'tgan</b>" if task.get("is_overdue") else ""
        lines.append(
            f"{icon} <b>{e(task['number'])}</b> — {e(task['title'])}\n"
            f"    {e(task['status_label'])} · ⏰ {format_due(task['due_at'])}{overdue}"
        )
    return "\n".join(lines)


def tasks_keyboard(config: Config, user: dict) -> InlineKeyboardMarkup | None:
    rows = [
        [app_button(config, f"{task['number']} — {task['title'][:40]}", f"tasks/{task['id']}")]
        for task in (user.get("tasks") or [])[:10]
    ]
    rows.append([app_button(config, "📱 Barcha topshiriqlar", "")])
    return inline(*rows)


def profile_text(user: dict) -> str:
    return (
        f"👤 <b>{e(user['full_name'])}</b>\n"
        f"Lavozim: {e(user.get('role'))}\n"
        f"Faol topshiriqlar: {len(user.get('tasks') or [])}\n"
        f"O'qilmagan bildirishnomalar: {user.get('unread_notifications', 0)}"
    )
