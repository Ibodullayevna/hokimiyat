"""Texts, keyboards and small parsing helpers (no network calls — easy to test)."""

import html
import re
from datetime import datetime, timedelta, timezone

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

BTN_NEW_TASK = "➕ Topshiriq yaratish"
BTN_TASKS = "📋 Topshiriqlarim"
BTN_NOTIFICATIONS = "🔔 Bildirishnomalar"
BTN_PROFILE = "👤 Profil"
BTN_HELP = "❓ Yordam"
BTN_CONTACT = "📱 Telefon raqamni yuborish"

BTN_SUBMIT = "📤 Hisobotni yuborish"
CB_SUBMIT = "rep:"
CB_LINK = "lnk:"
CB_MONITOR = "mon:"  # mon:<i|p>:<intake>:<task number>, buttons are made by the backend

MENU_BUTTONS = {BTN_NEW_TASK, BTN_TASKS, BTN_NOTIFICATIONS, BTN_PROFILE, BTN_HELP}

# Uzbekistan has no daylight saving time.
TASHKENT = timezone(timedelta(hours=5))
TITLE_LIMIT = 200
PAGE_SIZE = 8
CB_CANCEL = "new:cancel"
CB_CONFIRM = "new:confirm"

STATUS_ICONS = {
    "NEW": "🆕",
    "IN_PROGRESS": "🛠",
    "SUBMITTED": "📨",
    "AI_PROCESSING": "🤖",
    "MANUAL_REVIEW": "🔎",
    "REJECTED": "❌",
    "APPROVED": "✅",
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


def main_menu(user: dict) -> ReplyKeyboardMarkup:
    create = [[KeyboardButton(text=BTN_NEW_TASK)]] if user.get("can_create_task") else []
    return ReplyKeyboardMarkup(
        keyboard=[
            *create,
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
# Creating a task
# ---------------------------------------------------------------------------
def _cancel_row() -> list[InlineKeyboardButton]:
    return [InlineKeyboardButton(text="✖️ Bekor qilish", callback_data=CB_CANCEL)]


def cancel_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[_cancel_row()])


def choices(kind: str, items: list[dict], page: int = 0, *, skip: bool = False) -> InlineKeyboardMarkup:
    """One button per item (``kind:index``), split into pages."""
    start = page * PAGE_SIZE
    rows = [
        [InlineKeyboardButton(text=item["name"][:60], callback_data=f"{kind}:{index}")]
        for index, item in enumerate(items[start : start + PAGE_SIZE], start=start)
    ]
    arrows = []
    if page > 0:
        arrows.append(InlineKeyboardButton(text="⬅️", callback_data=f"page:{kind}:{page - 1}"))
    if start + PAGE_SIZE < len(items):
        arrows.append(InlineKeyboardButton(text="➡️", callback_data=f"page:{kind}:{page + 1}"))
    if arrows:
        rows.append(arrows)
    if skip:
        rows.append([InlineKeyboardButton(text="Guruhsiz", callback_data=f"{kind}:skip")])
    return InlineKeyboardMarkup(inline_keyboard=[*rows, _cancel_row()])


DUE_PROMPT = (
    "⏰ Ijro <b>muddatini</b> tanlang yoki yozing.\n"
    "Masalan: <code>25.01.2027 18:00</code> yoki <code>25.01.2027</code> (Toshkent vaqti)"
)


def due_keyboard() -> InlineKeyboardMarkup:
    options = [("Ertaga 18:00", 1), ("3 kun", 3), ("1 hafta", 7), ("1 oy", 30)]
    buttons = [InlineKeyboardButton(text=text, callback_data=f"due:{days}") for text, days in options]
    return InlineKeyboardMarkup(inline_keyboard=[buttons[:2], buttons[2:], _cancel_row()])


def quick_due(days: int, now: datetime | None = None) -> datetime:
    day = (now or datetime.now(TASHKENT)).astimezone(TASHKENT) + timedelta(days=days)
    return day.replace(hour=18, minute=0, second=0, microsecond=0)


def parse_due(text: str) -> datetime | None:
    """``25.01.2027 18:00`` or ``25.01.2027`` (end of the working day), Tashkent time."""
    value = " ".join(text.split())
    for pattern in ("%d.%m.%Y %H:%M", "%d.%m.%Y"):
        try:
            due = datetime.strptime(value, pattern)
        except ValueError:
            continue
        if pattern == "%d.%m.%Y":
            due = due.replace(hour=18)
        return due.replace(tzinfo=TASHKENT)
    return None


def confirm_keyboard(label: str = "✅ Yaratish") -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=label, callback_data=CB_CONFIRM)], _cancel_row()]
    )


def new_task_summary(data: dict) -> str:
    # Telegram messages are limited to 4096 characters; the full text still goes to the task.
    description = data["description"]
    if len(description) > 2000:
        description = description[:2000].rstrip() + "…"
    group = data.get("group")
    return (
        "<b>Tekshiring:</b>\n\n"
        f"<b>{e(data['title'])}</b>\n{e(description)}\n\n"
        f"📂 Yo'nalish: {e(data['direction']['name'])}\n"
        f"👤 Ijrochi: {e(data['executor']['name'])}\n"
        f"👥 Guruh: {e(group['name'] if group else 'guruhsiz')}\n"
        f"📎 Talab: {e(data['requirement']['label'])}\n"
        f"⏰ Muddat: {format_due(data['due_at'])}"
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
    f"{BTN_NEW_TASK} — ruxsati bor xodimlar uchun: yo'nalish, ijrochi va muddatni tanlab topshiriq berish\n"
    f"{BTN_TASKS} — faol topshiriqlaringiz, har birini ilovada ochish\n"
    f"{BTN_NOTIFICATIONS} — o'qilmagan bildirishnomalar\n"
    f"{BTN_PROFILE} — profilingiz\n\n"
    "<b>Ilovada</b>: topshiriqni qabul qilish, rasm/hujjat yuklash, jonli kamera fotosi, hisobot topshirish "
    "va muddat uzaytirishni so'rash.\n\n"
    "<b>Guruhda</b>: bot yuborgan topshiriq xabariga <b>javob (reply)</b> qilib rasm yoki hujjat yuboring — "
    "u topshiriqqa biriktiriladi. Yoki izohga topshiriq raqamini yozing (masalan, <code>T-00012</code>). "
    f"Hamma fayl yuborilgach, <b>{BTN_SUBMIT}</b> tugmasini bosing, shunda hisobot tekshirishga ketadi."
)


def submit_keyboard(task_id: str) -> InlineKeyboardMarkup:
    return inline([InlineKeyboardButton(text=BTN_SUBMIT, callback_data=f"{CB_SUBMIT}{task_id}")])


def choose_task_keyboard(message_id: int, tasks: list[dict]) -> InlineKeyboardMarkup:
    """The sender picks the task of a file that arrived without one."""
    return inline(
        *[
            [
                InlineKeyboardButton(
                    text=f"{task['number']} · {task['title'][:45]}", callback_data=f"{CB_LINK}{message_id}:{task['id']}"
                )
            ]
            for task in tasks[:10]
        ]
    )


def attached_text(number: str, files: int, needs_submit: bool, minutes: int = 0) -> str:
    what = f"{files} ta fayl" if files > 1 else "Fayl"
    text = f"✅ {what} <b>{e(number)}</b> topshiriqqa biriktirildi."
    if needs_submit:
        text += f"\nHammasi tayyor bo'lsa, «{BTN_SUBMIT}» tugmasini bosing."
        if minutes:
            text += f" Bosilmasa, hisobot oxirgi fayldan {minutes} daqiqa o'tib o'zi yuboriladi."
    return text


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


def link_keyboard(username: str) -> InlineKeyboardMarkup:
    button = InlineKeyboardButton(text="🔗 Hisobni ulash", url=f"https://t.me/{username}?start=link")
    return InlineKeyboardMarkup(inline_keyboard=[[button]])
