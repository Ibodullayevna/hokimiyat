"""Private chat: linking by phone, task list, profile, notifications."""

import logging

from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import Message, ReplyKeyboardRemove

from .. import ui
from ..api import ApiError, BackendApi
from ..config import Config

logger = logging.getLogger(__name__)

router = Router(name="private")
router.message.filter(F.chat.type == "private")


@router.message.outer_middleware()
async def leave_dialogue(handler, event: Message, data: dict):
    """A menu button or command ends an unfinished task dialogue instead of being taken as its answer."""
    text = event.text or ""
    if text in ui.MENU_BUTTONS or text.startswith("/"):
        await data["state"].clear()
    return await handler(event, data)


async def _load_user(message: Message, api: BackendApi) -> dict | None:
    try:
        user = await api.user(message.from_user.id)
    except ApiError as exc:
        await message.answer(exc.message)
        return None
    if not user.get("linked"):
        await message.answer(ui.WELCOME_UNLINKED, reply_markup=ui.contact_menu())
        return None
    return user


@router.message(CommandStart())
async def start(message: Message, command: CommandObject, api: BackendApi, config: Config):
    task_id = ui.parse_start_payload(command.args)
    user = await _load_user(message, api)
    if user is None:
        return
    await message.answer(ui.welcome_linked(user), reply_markup=ui.main_menu(user))
    if task_id:
        markup = ui.inline([ui.app_button(config, "📱 Topshiriqni ochish", f"tasks/{task_id}")])
        await message.answer(
            "Topshiriqni ilovada ochish uchun tugmani bosing." if markup else "Mini ilova manzili sozlanmagan.",
            reply_markup=markup,
        )
    else:
        markup = ui.inline([ui.app_button(config, "📱 Ilovani ochish")])
        if markup:
            await message.answer("Ilova:", reply_markup=markup)


@router.message(F.contact)
async def contact(message: Message, api: BackendApi):
    shared = message.contact
    if shared.user_id != message.from_user.id:
        await message.answer("Iltimos, tugma orqali <b>o'z</b> raqamingizni yuboring.", reply_markup=ui.contact_menu())
        return
    phone = shared.phone_number if shared.phone_number.startswith("+") else f"+{shared.phone_number}"
    try:
        await api.link_phone(message.from_user.id, phone)
    except ApiError as exc:
        if exc.status == 404:
            await _request_registration(message, api, phone)
            return
        await message.answer(exc.message, reply_markup=ReplyKeyboardRemove())
        return
    user = await api.user(message.from_user.id)
    await message.answer("✅ Telegram hisobingiz xodim profilingizga bog'landi.")
    await message.answer(ui.welcome_linked(user), reply_markup=ui.main_menu(user))


async def _request_registration(message: Message, api: BackendApi, phone: str):
    full_name = ui.display_name(message.from_user)
    try:
        await api.registration_request(message.from_user.id, full_name, phone)
    except ApiError as exc:
        await message.answer(exc.message, reply_markup=ReplyKeyboardRemove())
        return
    await message.answer(
        "Bu raqam xodimlar ro'yxatida topilmadi. Ro'yxatdan o'tish so'rovingiz administratorga yuborildi — "
        "tasdiqlangach, /start ni qayta bosing.",
        reply_markup=ReplyKeyboardRemove(),
    )


@router.message(Command("tasks"))
@router.message(F.text == ui.BTN_TASKS)
async def tasks(message: Message, api: BackendApi, config: Config):
    user = await _load_user(message, api)
    if user is None:
        return
    await message.answer(ui.tasks_text(user), reply_markup=ui.tasks_keyboard(config, user))


@router.message(Command("profile"))
@router.message(F.text == ui.BTN_PROFILE)
async def profile(message: Message, api: BackendApi, config: Config):
    user = await _load_user(message, api)
    if user is None:
        return
    await message.answer(
        ui.profile_text(user), reply_markup=ui.inline([ui.app_button(config, "👤 Profilni ochish", "profile")])
    )


@router.message(Command("notifications"))
@router.message(F.text == ui.BTN_NOTIFICATIONS)
async def notifications(message: Message, api: BackendApi, config: Config):
    user = await _load_user(message, api)
    if user is None:
        return
    unread = user.get("unread_notifications", 0)
    text = f"🔔 O'qilmagan bildirishnomalar: <b>{unread}</b>" if unread else "🔔 Yangi bildirishnomalar yo'q."
    await message.answer(text, reply_markup=ui.inline([ui.app_button(config, "🔔 Ochish", "notifications")]))


@router.message(Command("help"))
@router.message(F.text == ui.BTN_HELP)
async def help_(message: Message):
    await message.answer(ui.HELP_TEXT)
