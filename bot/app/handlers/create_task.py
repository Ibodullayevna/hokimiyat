"""Private chat: step-by-step task creation for employees with the CREATE_TASK permission."""

import logging
from datetime import datetime

from aiogram import F, Router
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message

from .. import ui
from ..api import ApiError, BackendApi
from ..config import Config

logger = logging.getLogger(__name__)

router = Router(name="create_task")
router.message.filter(F.chat.type == "private")
router.callback_query.filter(F.message.chat.type == "private")


class NewTask(StatesGroup):
    direction = State()
    executor = State()
    group = State()
    title = State()
    description = State()
    requirement = State()
    due = State()
    confirm = State()


@router.message(Command("new"))
@router.message(F.text == ui.BTN_NEW_TASK)
async def begin(message: Message, state: FSMContext, api: BackendApi):
    await state.clear()
    try:
        options = await api.task_options(message.from_user.id)
    except ApiError as exc:
        await message.answer(ui.e(exc.message))
        return
    # Directions without executors cannot receive a task.
    options["directions"] = [item for item in options["directions"] if item["executors"]]
    if not options["directions"]:
        await message.answer("Topshiriq berish uchun faol ijrochisi bor yo'nalish topilmadi.")
        return
    await state.update_data(options=options)
    await state.set_state(NewTask.direction)
    await message.answer(
        "➕ <b>Yangi topshiriq</b>\n\nYo'nalishni tanlang:", reply_markup=ui.choices("dir", options["directions"])
    )


@router.callback_query(F.data == ui.CB_CANCEL)
async def cancel(query: CallbackQuery, state: FSMContext):
    await state.clear()
    await query.answer()
    await query.message.edit_text("Topshiriq yaratish bekor qilindi.")


@router.callback_query(StateFilter(NewTask.direction, NewTask.executor, NewTask.group), F.data.startswith("page:"))
async def turn_page(query: CallbackQuery, state: FSMContext):
    _, kind, page = query.data.split(":")
    data = await state.get_data()
    items = _items(data, kind)
    await query.answer()
    await query.message.edit_reply_markup(reply_markup=ui.choices(kind, items, int(page), skip=kind == "group"))


def _items(data: dict, kind: str) -> list[dict]:
    if kind == "dir":
        return data["options"]["directions"]
    return data["direction"]["executors" if kind == "exec" else "groups"]


async def _picked(query: CallbackQuery, state: FSMContext, kind: str) -> dict:
    data = await state.get_data()
    return _items(data, kind)[int(query.data.split(":")[1])]


@router.callback_query(NewTask.direction, F.data.startswith("dir:"))
async def pick_direction(query: CallbackQuery, state: FSMContext):
    direction = await _picked(query, state, "dir")
    await state.update_data(direction=direction)
    await state.set_state(NewTask.executor)
    await query.answer()
    await query.message.edit_text(
        f"📂 Yo'nalish: <b>{ui.e(direction['name'])}</b>\n\nIjrochini tanlang:",
        reply_markup=ui.choices("exec", direction["executors"]),
    )


@router.callback_query(NewTask.executor, F.data.startswith("exec:"))
async def pick_executor(query: CallbackQuery, state: FSMContext):
    executor = await _picked(query, state, "exec")
    data = await state.update_data(executor=executor, group=None)
    await query.answer()
    done = f"📂 Yo'nalish: <b>{ui.e(data['direction']['name'])}</b>\n👤 Ijrochi: <b>{ui.e(executor['name'])}</b>"
    if data["direction"]["groups"]:
        await state.set_state(NewTask.group)
        await query.message.edit_text(
            f"{done}\n\nTopshiriq qaysi Telegram guruhga yuborilsin?",
            reply_markup=ui.choices("group", data["direction"]["groups"], skip=True),
        )
        return
    await query.message.edit_text(done)
    await _ask_title(query.message, state)


@router.callback_query(NewTask.group, F.data.startswith("group:"))
async def pick_group(query: CallbackQuery, state: FSMContext):
    group = None if query.data == "group:skip" else await _picked(query, state, "group")
    await state.update_data(group=group)
    await query.answer()
    await query.message.edit_text(f"👥 Guruh: <b>{ui.e(group['name'] if group else 'guruhsiz')}</b>")
    await _ask_title(query.message, state)


async def _ask_title(message: Message, state: FSMContext):
    await state.set_state(NewTask.title)
    await message.answer("✏️ Topshiriq <b>nomini</b> yozing:", reply_markup=ui.cancel_keyboard())


@router.message(NewTask.title, F.text)
async def enter_title(message: Message, state: FSMContext):
    title = " ".join(message.text.split())
    if not title or len(title) > ui.TITLE_LIMIT:
        await message.answer(f"Nom 1–{ui.TITLE_LIMIT} belgidan iborat bo'lsin. Qayta yozing:")
        return
    await state.update_data(title=title)
    await state.set_state(NewTask.description)
    await message.answer("📝 Topshiriq <b>matnini</b> batafsil yozing:", reply_markup=ui.cancel_keyboard())


@router.message(NewTask.description, F.text)
async def enter_description(message: Message, state: FSMContext):
    data = await state.update_data(description=message.text.strip())
    await state.set_state(NewTask.requirement)
    await message.answer(
        "📎 Qanday hisobot talab qilinadi?",
        reply_markup=ui.choices("req", [{"name": item["label"]} for item in data["options"]["requirements"]]),
    )


@router.callback_query(NewTask.requirement, F.data.startswith("req:"))
async def pick_requirement(query: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    requirement = data["options"]["requirements"][int(query.data.split(":")[1])]
    await state.update_data(requirement=requirement)
    await state.set_state(NewTask.due)
    await query.answer()
    await query.message.edit_text(f"📎 Talab: <b>{ui.e(requirement['label'])}</b>")
    await query.message.answer(ui.DUE_PROMPT, reply_markup=ui.due_keyboard())


@router.callback_query(NewTask.due, F.data.startswith("due:"))
async def pick_due(query: CallbackQuery, state: FSMContext):
    due = ui.quick_due(int(query.data.split(":")[1]))
    await query.answer()
    await query.message.edit_reply_markup(reply_markup=None)
    await _confirm(query.message, state, due)


@router.message(NewTask.due, F.text)
async def enter_due(message: Message, state: FSMContext):
    due = ui.parse_due(message.text)
    if due is None:
        await message.answer("Sana tushunarsiz. Masalan: <code>25.01.2027 18:00</code>")
        return
    if due <= datetime.now(ui.TASHKENT):
        await message.answer("Bu vaqt o'tib ketgan. Kelajakdagi muddatni yozing:")
        return
    await _confirm(message, state, due)


async def _confirm(message: Message, state: FSMContext, due: datetime):
    data = await state.update_data(due_at=due.isoformat())
    await state.set_state(NewTask.confirm)
    await message.answer(ui.new_task_summary(data), reply_markup=ui.confirm_keyboard())


@router.callback_query(NewTask.confirm, F.data == ui.CB_CONFIRM)
async def submit(query: CallbackQuery, state: FSMContext, api: BackendApi, config: Config):
    data = await state.get_data()
    # Leave the confirm state first, so a double tap cannot create the task twice.
    await state.set_state(None)
    await query.answer()
    try:
        task = await api.create_task(
            telegram_id=str(query.from_user.id),
            title=data["title"],
            description=data["description"],
            direction=data["direction"]["id"],
            executor=data["executor"]["id"],
            group=data["group"]["id"] if data.get("group") else None,
            due_at=data["due_at"],
            requirement=data["requirement"]["value"],
        )
    except ApiError as exc:
        # Keep the answers: the user may retry (e.g. after a connection failure) or cancel.
        await state.set_state(NewTask.confirm)
        await query.message.answer(f"⚠️ {ui.e(exc.message)}", reply_markup=ui.confirm_keyboard("🔁 Qayta urinish"))
        return
    await state.clear()
    await query.message.edit_reply_markup(reply_markup=None)
    await query.message.answer(
        f"✅ <b>{ui.e(task['number'])}</b> yaratildi va ijrochiga yuborildi.",
        reply_markup=ui.inline([ui.app_button(config, "📱 Topshiriqni ochish", f"tasks/{task['id']}")]),
    )


@router.message(StateFilter(NewTask.title, NewTask.description, NewTask.due))
async def text_expected(message: Message):
    await message.answer("Iltimos, matn ko'rinishida yozing.", reply_markup=ui.cancel_keyboard())


@router.message(StateFilter(NewTask))
async def button_expected(message: Message):
    await message.answer("Yuqoridagi tugmalardan birini tanlang.", reply_markup=ui.cancel_keyboard())


@router.callback_query()
async def outdated(query: CallbackQuery):
    """A button from an abandoned or restarted dialogue."""
    await query.answer("Bu tugma eskirgan. «➕ Topshiriq yaratish»ni qayta bosing.", show_alert=True)
