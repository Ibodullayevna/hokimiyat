"""Groups: registration when the bot is added, member tracking, photos/documents → tasks."""

import logging
import time

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.types import ChatMemberUpdated, Message, ReactionTypeEmoji

from .. import ui
from ..api import ApiError, BackendApi
from ..config import Config

logger = logging.getLogger(__name__)

GROUP_TYPES = {"group", "supergroup"}
ACTIVE_STATUSES = {"member", "administrator", "creator", "restricted"}
MAX_DOWNLOAD = 20 * 1024 * 1024  # Bot API getFile limit

router = Router(name="group")
router.message.filter(F.chat.type.in_(GROUP_TYPES))

_seen_members: dict[tuple[int, int], float] = {}
_album_numbers: dict[str, str] = {}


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


# ---------------------------------------------------------------------------
# Photos and documents
# ---------------------------------------------------------------------------
@router.message(F.photo | F.document)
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
    if not reply_to_bot and not task_number:
        if message.document:
            await _to_inbox(message, bot, api)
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
            reply_to_message_id=reply.message_id if reply_to_bot else None,
            task_number=task_number,
        )
    except ApiError as exc:
        await message.reply(f"⚠️ {ui.e(exc.message)}")
        return
    await message.reply(f"✅ <b>{ui.e(result['task_number'])}</b> topshiriqqa biriktirildi.")


async def _download(message: Message, bot: Bot) -> tuple[str, bytes, str] | None:
    if message.photo:
        item = message.photo[-1]  # largest size
        filename, content_type = f"foto_{message.chat.id}_{message.message_id}.jpg".replace("-", ""), "image/jpeg"
    else:
        item = message.document
        filename = item.file_name or f"fayl_{message.message_id}"
        content_type = item.mime_type or "application/octet-stream"
    if item.file_size and item.file_size > MAX_DOWNLOAD:
        await message.reply("⚠️ Fayl 20 MB dan katta. Uni ilova orqali yuklang.")
        return None
    buffer = await bot.download(item)
    return filename, buffer.read(), content_type


async def _to_inbox(message: Message, bot: Bot, api: BackendApi) -> None:
    """Documents not addressed to a task go to the "unclassified" inbox of the group's direction."""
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
        )
    except ApiError as exc:
        logger.info("Hujjat inboxga tushmadi (%s): %s", message.chat.id, exc.message)
        return
    try:
        await message.react([ReactionTypeEmoji(emoji="👌")])
    except Exception:  # noqa: BLE001 — reactions may be disabled in the group
        pass


@router.message()
async def any_message(message: Message, api: BackendApi, config: Config):
    await track_member(message, api, config)
