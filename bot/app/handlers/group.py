"""Groups: registration when the bot is added, member tracking, photos/documents → tasks."""

import asyncio
import logging
import time

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, ChatMemberUpdated, Message, ReactionTypeEmoji

from .. import ui
from ..api import ApiError, BackendApi
from ..config import Config

logger = logging.getLogger(__name__)

GROUP_TYPES = {"group", "supergroup"}
ACTIVE_STATUSES = {"member", "administrator", "creator", "restricted"}
MAX_DOWNLOAD = 20 * 1024 * 1024  # Bot API getFile limit

ALBUM_WAIT = 3.0  # seconds to collect the files of one album before answering
LINK_PROMPT_EVERY = 6 * 60 * 60  # seconds between two "link your account" answers to one person
MIN_REPORT_TEXT = 10  # shorter replies ("Xo'p") are not a report

router = Router(name="group")
router.message.filter(F.chat.type.in_(GROUP_TYPES))
router.callback_query.filter(F.message.chat.type.in_(GROUP_TYPES))

_seen_members: dict[tuple[int, int], float] = {}
_album_numbers: dict[str, str] = {}
_album_files: dict[tuple[int, str], int] = {}
_link_prompts: dict[tuple[int, int], float] = {}


async def track_member(message: Message, api: BackendApi, config: Config) -> None:
    """Remember who writes in the group (throttled), so members can open its tasks in the Mini App."""
    user = message.from_user
    if user is None or user.is_bot:
        return
    key = (message.chat.id, user.id)
    now = time.monotonic()
    if now - _seen_members.get(key, 0) < config.member_cache_seconds:
        return
    _seen_members[key] = now
    try:
        await api.sync_member(message.chat.id, user.id, ui.display_name(user), user.username or "", True)
    except ApiError as exc:
        if exc.status != 404:  # 404: the group is not registered yet
            logger.info("A'zoni qayd etib bo'lmadi: %s", exc.message)


# ---------------------------------------------------------------------------
# Bot added to / removed from a group
# ---------------------------------------------------------------------------
@router.my_chat_member(F.chat.type.in_(GROUP_TYPES))
async def bot_membership(event: ChatMemberUpdated, bot: Bot, api: BackendApi):
    new_status = event.new_chat_member.status
    old_status = event.old_chat_member.status
    chat = event.chat
    try:
        if new_status in ACTIVE_STATUSES:
            group = await api.sync_group(chat.id, chat.title or "", "joined")
            if old_status in {"left", "kicked"}:
                await bot.send_message(chat.id, _registered_text(chat.id, group))
        elif new_status in {"left", "kicked"}:
            await api.sync_group(chat.id, chat.title or "", "left")
    except ApiError as exc:
        logger.warning("Guruhni ro'yxatga olib bo'lmadi (%s): %s", chat.id, exc.message)


def _registered_text(chat_id: int, group: dict | None) -> str:
    status = (group or {}).get("status")
    lines = ["👋 Assalomu alaykum! Hokimlik topshiriqlar boti guruhga qo'shildi.", ""]
    if status == "ACTIVE":
        lines.append(
            f"Guruh faol: yangi topshiriqlar shu yerga yuboriladi ({ui.e((group or {}).get('direction_name'))})."
        )
    else:
        lines.append(
            "Guruh ro'yxatga olindi va <b>administrator tasdiqlashini</b> kutmoqda. Web paneldagi "
            "«Telegram guruhlar» bo'limida yo'nalishni tanlab, holatini «Faol» qiling."
        )
    lines += [
        "",
        f"Guruh ID: <code>{chat_id}</code>",
        "",
        "ℹ️ Bot a'zolarni ko'rishi va barcha rasmlarni qabul qilishi uchun uni guruh <b>administratori</b> qiling.",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Members
# ---------------------------------------------------------------------------
@router.chat_member(F.chat.type.in_(GROUP_TYPES))
async def member_update(event: ChatMemberUpdated, api: BackendApi):
    user = event.new_chat_member.user
    if user.is_bot:
        return
    status = event.new_chat_member.status
    active = status in ACTIVE_STATUSES and getattr(event.new_chat_member, "is_member", True) is not False
    _seen_members.pop((event.chat.id, user.id), None)
    try:
        await api.sync_member(event.chat.id, user.id, ui.display_name(user), user.username or "", active)
    except ApiError as exc:
        logger.info("A'zo yangilanmadi: %s", exc.message)


@router.message(F.new_chat_members)
async def members_joined(message: Message, api: BackendApi):
    for user in message.new_chat_members:
        if user.is_bot:
            continue
        try:
            await api.sync_member(message.chat.id, user.id, ui.display_name(user), user.username or "", True)
        except ApiError:
            pass


@router.message(F.left_chat_member)
async def member_left(message: Message, api: BackendApi):
    user = message.left_chat_member
    if user.is_bot:
        return
    _seen_members.pop((message.chat.id, user.id), None)
    try:
        await api.sync_member(message.chat.id, user.id, ui.display_name(user), user.username or "", False)
    except ApiError:
        pass


@router.message(Command("id"))
async def chat_id(message: Message, api: BackendApi, config: Config):
    await track_member(message, api, config)
    await message.reply(f"Guruh ID: <code>{message.chat.id}</code>")


@router.message(Command("reyting"))
async def rating(message: Message, api: BackendApi, config: Config):
    await track_member(message, api, config)
    try:
        result = await api.rating(message.chat.id, message.from_user.id)
    except ApiError as exc:
        await message.reply(f"⚠️ {ui.e(exc.message)}")
        return
    if not result["monitored"]:
        await message.reply("Bu guruhda monitoring yoqilmagan.")
        return
    for text in result["messages"] or ["Hozir reyting uchun topshiriq yo'q."]:
        await message.answer(text)


# ---------------------------------------------------------------------------
# Photos and documents
# ---------------------------------------------------------------------------
@router.message(F.photo | F.document | F.video)
async def media(message: Message, bot: Bot, api: BackendApi, config: Config):
    await track_member(message, api, config)

    task_number = ui.find_task_number(message.caption)
    if message.media_group_id:
        if task_number:
            _album_numbers[message.media_group_id] = task_number
        else:
            task_number = _album_numbers.get(message.media_group_id, "")
        if len(_album_numbers) > 500:
            _album_numbers.clear()

    reply = message.reply_to_message
    reply_to_bot = bool(reply and reply.from_user and reply.from_user.id == bot.id)
    mode = await _route(message, api, reply_to_bot or bool(task_number))
    if mode == "link":
        await _ask_to_link(message, bot)
        return
    if mode == "intake":
        await _send_to_monitoring(message, bot, api, reply.message_id if reply_to_bot else None, task_number)
        return
    if not reply_to_bot and not task_number:
        await _ask_task(message, bot, api)
        return

    upload = await _download(message, bot)
    if upload is None:
        return
    filename, content, content_type = upload
    try:
        result = await api.upload_to_task(
            chat_id=message.chat.id,
            sender_id=message.from_user.id,
            sender_name=ui.display_name(message.from_user),
            filename=filename,
            content=content,
            content_type=content_type,
            message=_message_data(message),
            reply_to_message_id=reply.message_id if reply_to_bot else None,
            task_number=task_number,
        )
    except ApiError as exc:
        await message.reply(f"⚠️ {ui.e(exc.message)}")
        return
    files = await _album_size(message)
    if not files:
        return
    needs_submit = bool(result.get("needs_submit"))
    await message.reply(
        ui.attached_text(result["task_number"], files, needs_submit, result.get("auto_submit_minutes", 0)),
        reply_markup=ui.submit_keyboard(result["task_id"]) if needs_submit else None,
    )


async def _route(message: Message, api: BackendApi, has_hint: bool) -> str:
    try:
        return (await api.route(message.chat.id, message.from_user.id, has_hint)).get("mode", "legacy")
    except ApiError as exc:
        # An older or unreachable backend: work as before, that way reports its own errors.
        logger.info("Yo'nalish aniqlanmadi (%s): %s", message.chat.id, exc.message)
        return "legacy"


async def _send_to_monitoring(
    message: Message, bot: Bot, api: BackendApi, reply_to: int | None, task_number: str
) -> None:
    """The backend recognizes the mahalla and the task in the background and answers in the group itself."""
    upload = await _download(message, bot)
    if upload is None:
        return
    filename, content, content_type = upload
    try:
        await api.intake(
            chat_id=message.chat.id,
            sender_id=message.from_user.id,
            sender_name=ui.display_name(message.from_user),
            filename=filename,
            content=content,
            content_type=content_type,
            message=_message_data(message),
            reply_to_message_id=reply_to,
            task_number=task_number,
        )
    except ApiError as exc:
        await message.reply(f"⚠️ {ui.e(exc.message)}")
        return
    await _react(message, "👀")


async def _react(message: Message, emoji: str) -> None:
    try:
        await message.react([ReactionTypeEmoji(emoji=emoji)])
    except Exception:  # noqa: BLE001 — reactions may be disabled in the group
        pass


async def _ask_to_link(message: Message, bot: Bot) -> None:
    """The mahalla is known by the Telegram account, so the account has to be linked once."""
    if message.from_user.is_bot:
        return
    key = (message.chat.id, message.from_user.id)
    now = time.monotonic()
    if key in _link_prompts and now - _link_prompts[key] < LINK_PROMPT_EVERY:
        return
    _link_prompts[key] = now
    username = (await bot.me()).username
    await message.reply(
        "👤 Sizni tanimadim, shuning uchun fayl qabul qilinmadi. Tugmani bosib, botga telefon raqamingizni yuboring. "
        "Bu bir marta qilinadi, keyin fayllarni shu yerga tashlayverasiz.",
        reply_markup=ui.link_keyboard(username),
    )


def _message_data(message: Message) -> dict:
    return {
        "message_id": message.message_id,
        "media_group_id": message.media_group_id or "",
        "caption": message.caption or "",
        "sent_at": message.date.isoformat(),
    }


async def _album_size(message: Message) -> int:
    """How many files to mention in the answer. An album gets one answer: the other files return 0."""
    album = message.media_group_id
    if not album:
        return 1
    key = (message.chat.id, album)
    if key in _album_files:
        _album_files[key] += 1
        return 0
    if len(_album_files) > 500:
        _album_files.clear()
    _album_files[key] = 1
    await asyncio.sleep(ALBUM_WAIT)
    return _album_files.get(key, 1)


async def _download(message: Message, bot: Bot) -> tuple[str, bytes, str] | None:
    chat = str(message.chat.id).replace("-", "")
    if message.photo:
        item = message.photo[-1]  # largest size
        filename, content_type = f"foto_{chat}_{message.message_id}.jpg", "image/jpeg"
    elif message.video:
        item = message.video
        content_type = item.mime_type or "video/mp4"
        extension = "mov" if content_type == "video/quicktime" else "mp4"
        filename = f"video_{chat}_{message.message_id}.{extension}"
    else:
        item = message.document
        filename = item.file_name or f"fayl_{message.message_id}"
        content_type = item.mime_type or "application/octet-stream"
    if item.file_size and item.file_size > MAX_DOWNLOAD:
        await message.reply("⚠️ Fayl 20 MB dan katta. Uni ilova orqali yuklang.")
        return None
    buffer = await bot.download(item)
    return filename, buffer.read(), content_type


async def _ask_task(message: Message, bot: Bot, api: BackendApi) -> None:
    """The file names no task. The bot never guesses: it keeps the file and lets the sender choose."""
    try:
        tasks = await api.open_tasks(message.chat.id)
    except ApiError as exc:
        logger.info("Ochiq topshiriqlar olinmadi (%s): %s", message.chat.id, exc.message)
        tasks = []
    # Documents were always kept in the inbox; ordinary group photos matter only when a report is awaited.
    if not message.document and not any(task.get("review_mode") == "AI" for task in tasks):
        return
    upload = await _download(message, bot)
    if upload is None:
        return
    filename, content, content_type = upload
    try:
        await api.send_to_inbox(
            chat_id=message.chat.id,
            sender_id=message.from_user.id,
            sender_name=ui.display_name(message.from_user),
            filename=filename,
            content=content,
            content_type=content_type,
            message=_message_data(message),
        )
    except ApiError as exc:
        logger.info("Fayl inboxga tushmadi (%s): %s", message.chat.id, exc.message)
        return
    if tasks:
        if await _album_size(message):
            await message.reply(
                "❓ Bu fayl qaysi topshiriqqa tegishli? Pastdan tanlang.",
                reply_markup=ui.choose_task_keyboard(message.message_id, tasks),
            )
        return
    await _react(message, "👌")


# ---------------------------------------------------------------------------
# Report buttons and text
# ---------------------------------------------------------------------------
@router.callback_query(F.data.startswith(ui.CB_LINK))
async def link_file(callback: CallbackQuery, api: BackendApi):
    message_id, _, task_id = callback.data.removeprefix(ui.CB_LINK).partition(":")
    if callback.message is None or not message_id.isdigit():
        await callback.answer("Xabar eskirgan.", show_alert=True)
        return
    try:
        result = await api.link_files(callback.message.chat.id, int(message_id), callback.from_user.id, task_id)
    except ApiError as exc:
        await callback.answer(exc.message[:200], show_alert=True)
        return
    needs_submit = bool(result.get("needs_submit"))
    await callback.message.edit_text(
        ui.attached_text(result["task_number"], result["files"], needs_submit),
        reply_markup=ui.submit_keyboard(result["task_id"]) if needs_submit else None,
    )
    await callback.answer()


@router.callback_query(F.data.startswith(ui.CB_MONITOR))
async def confirm_task(callback: CallbackQuery, api: BackendApi):
    """The sender tells the monitoring which task a file or a protocol belongs to."""
    kind, _, rest = callback.data.removeprefix(ui.CB_MONITOR).partition(":")
    intake, _, task = rest.partition(":")
    if callback.message is None or not (intake.isdigit() and task.isdigit()):
        await callback.answer("Xabar eskirgan.", show_alert=True)
        return
    try:
        result = await api.confirm(callback.message.chat.id, callback.from_user.id, kind, int(intake), int(task))
    except ApiError as exc:
        await callback.answer(exc.message[:200], show_alert=True)
        return
    submit = result.get("submit_task")
    await callback.message.edit_text(result["text"], reply_markup=ui.submit_keyboard(submit) if submit else None)
    await callback.answer()


@router.callback_query(F.data.startswith(ui.CB_SUBMIT))
async def submit_report(callback: CallbackQuery, api: BackendApi):
    if callback.message is None:
        await callback.answer("Xabar eskirgan.", show_alert=True)
        return
    task_id = callback.data.removeprefix(ui.CB_SUBMIT)
    try:
        task = await api.submit_report(
            callback.message.chat.id, callback.from_user.id, ui.display_name(callback.from_user), task_id
        )
    except ApiError as exc:
        await callback.answer(exc.message[:200], show_alert=True)
        return
    await callback.answer("Hisobot yuborildi.")
    await callback.message.answer(
        f"📨 <b>{ui.e(task['number'])}</b> bo'yicha hisobot tekshirishga yuborildi. Natija shu guruhga yoziladi."
    )


@router.message(F.text & F.reply_to_message)
async def text_report(message: Message, bot: Bot, api: BackendApi, config: Config):
    """A text reply to a task post is part of the report; other talk is ignored."""
    await track_member(message, api, config)
    reply = message.reply_to_message
    if not reply.from_user or reply.from_user.id != bot.id or message.text.startswith("/"):
        return
    if len(message.text.strip()) < MIN_REPORT_TEXT:
        return
    try:
        result = await api.group_text(
            chat_id=str(message.chat.id),
            message_id=message.message_id,
            reply_to_message_id=reply.message_id,
            sender_telegram_id=str(message.from_user.id),
            sender_name=ui.display_name(message.from_user),
            text=message.text,
            sent_at=message.date.isoformat(),
        )
    except ApiError as exc:
        logger.info("Matn hisobotga qo'shilmadi (%s): %s", message.chat.id, exc.message)
        return
    await message.reply(
        f"✍️ Matn <b>{ui.e(result['task_number'])}</b> hisobotiga qo'shildi.",
        reply_markup=ui.submit_keyboard(result["task_id"]),
    )


@router.message()
async def any_message(message: Message, api: BackendApi, config: Config):
    await track_member(message, api, config)
