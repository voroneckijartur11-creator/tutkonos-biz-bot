import asyncio
import logging
import os
import sqlite3
from aiohttp import web
from aiogram import Bot, Dispatcher, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    BusinessConnection,
    BusinessMessagesDeleted,
    Message,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TOKEN = os.getenv("BOT_TOKEN", "9256840215:AAEDsTWWYaf0qGr72WTDSJ9gcNJFKqdE4PE")

conn = sqlite3.connect("business_bot.db", check_same_thread=False)
cur = conn.cursor()
cur.execute("""
CREATE TABLE IF NOT EXISTS business_messages (
    business_connection_id TEXT,
    chat_id INTEGER,
    message_id INTEGER,
    user_id INTEGER,
    username TEXT,
    text TEXT,
    media_type TEXT,
    file_id TEXT,
    PRIMARY KEY (business_connection_id, chat_id, message_id)
)
""")
conn.commit()

router = Router()


def extract_media(msg: Message) -> tuple[str | None, str | None]:
    if msg.photo:
        return "photo", msg.photo[-1].file_id
    if msg.video:
        return "video", msg.video.file_id
    if msg.voice:
        return "voice", msg.voice.file_id
    if msg.video_note:
        return "video_note", msg.video_note.file_id
    if msg.animation:
        return "animation", msg.animation.file_id
    if msg.document:
        return "document", msg.document.file_id
    return None, None


async def get_business_owner_id(bot: Bot, conn_id: str) -> int | None:
    try:
        info = await bot.get_business_connection(business_connection_id=conn_id)
        if info and info.user:
            return info.user.id
    except Exception as e:
        logger.warning(f"get_business_connection failed: {e}")

    try:
        raw = await bot.session(
            bot,
            method_name="getBusinessConnection",
            data={"business_connection_id": conn_id},
        )
        if isinstance(raw, dict):
            return raw.get("user", {}).get("id")
    except Exception as e:
        logger.warning(f"raw getBusinessConnection failed: {e}")
    return None


@router.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "Бот запущений і готовий до роботи.\n\n"
        "1. Підключи його в Telegram: Налаштування → Telegram Business → Чатботи.\n"
        "2. Він зберігатиме повідомлення та присилатиме сповіщення про редагування й видалення.\n"
        "Команди: /stats, /clear_db"
    )


@router.message(Command("stats"))
async def cmd_stats(message: Message):
    cur.execute("SELECT COUNT(*) FROM business_messages")
    total = cur.fetchone()[0]
    await message.answer(f"Збережено повідомлень у базі: {total}")


@router.message(Command("clear_db"))
async def cmd_clear_db(message: Message):
    cur.execute("DELETE FROM business_messages")
    conn.commit()
    await message.answer("Базу збережених повідомлень очищено.")


@router.business_connection()
async def on_business_connection(conn_info: BusinessConnection, bot: Bot):
    logger.info(f"Business connection update: id={conn_info.id}, enabled={conn_info.is_enabled}")
    state = "увімкнено" if conn_info.is_enabled else "вимкнено"
    await bot.send_message(conn_info.user.id, f"Business-з'єднання {state}.")


@router.business_message()
async def on_business_message(message: Message, bot: Bot):
    conn_id = message.business_connection_id
    logger.info(f"business_message: conn={conn_id}, chat={message.chat.id}, msg={message.message_id}")
    if not conn_id:
        return

    content = message.text or message.caption or ""
    media_type, file_id = extract_media(message)

    if getattr(message, "has_protected_content", False) or getattr(message, "self_destruct_period", None):
        owner_id = await get_business_owner_id(bot, conn_id)
        if owner_id and media_type and file_id:
            who = (
                f"@{message.from_user.username}"
                if message.from_user and message.from_user.username
                else "користувач"
            )
            await bot.send_photo(
                owner_id,
                photo=file_id,
                caption=f"⏳ Тимчасове медіа від {who}",
            )

    cur.execute("""
        INSERT OR REPLACE INTO business_messages
        (business_connection_id, chat_id, message_id, user_id, username, text, media_type, file_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        conn_id,
        message.chat.id,
        message.message_id,
        message.from_user.id if message.from_user else None,
        message.from_user.username if message.from_user else None,
        content,
        media_type,
        file_id,
    ))
    conn.commit()


@router.edited_business_message()
async def on_edited_business_message(message: Message, bot: Bot):
    conn_id = message.business_connection_id
    logger.info(f"edited_business_message: conn={conn_id}, chat={message.chat.id}, msg={message.message_id}")
    if not conn_id:
        return

    cur.execute("""
        SELECT text FROM business_messages
        WHERE business_connection_id = ? AND chat_id = ? AND message_id = ?
    """, (conn_id, message.chat.id, message.message_id))
    row = cur.fetchone()
    old_text = row[0] if row else "[немає в базі]"
    new_text = message.text or message.caption or "[без тексту]"

    cur.execute("""
        UPDATE business_messages
        SET text = ?
        WHERE business_connection_id = ? AND chat_id = ? AND message_id = ?
    """, (new_text, conn_id, message.chat.id, message.message_id))
    conn.commit()

    owner_id = await get_business_owner_id(bot, conn_id)
    if owner_id:
        who = (
            f"@{message.from_user.username}"
            if message.from_user and message.from_user.username
            else "користувач"
        )
        await bot.send_message(
            owner_id,
            f"✏️ Змінено ({who})\nБуло: {old_text}\nСтало: {new_text}",
        )


@router.deleted_business_messages()
async def on_deleted_business_messages(deleted: BusinessMessagesDeleted, bot: Bot):
    conn_id = deleted.business_connection_id
    logger.info(f"deleted_business_messages: conn={conn_id}, chat={deleted.chat.id}, ids={deleted.message_ids}")
    owner_id = await get_business_owner_id(bot, conn_id)
    if not owner_id:
        return

    for msg_id in deleted.message_ids:
        cur.execute("""
            SELECT text, media_type, file_id, username
            FROM business_messages
            WHERE business_connection_id = ? AND chat_id = ? AND message_id = ?
        """, (conn_id, deleted.chat.id, msg_id))
        row = cur.fetchone()
        if not row:
            continue

        old_text, media_type, file_id, username = row
        who = f"@{username}" if username else "користувач"
        text_line = f"🗑 Видалено ({who})\n{old_text or '[без тексту]'}"

        if media_type == "photo" and file_id:
            await bot.send_photo(owner_id, photo=file_id, caption=text_line)
        elif media_type == "video" and file_id:
            await bot.send_video(owner_id, video=file_id, caption=text_line)
        elif media_type == "voice" and file_id:
            await bot.send_voice(owner_id, voice=file_id, caption=text_line)
        elif media_type == "animation" and file_id:
            await bot.send_animation(owner_id, animation=file_id, caption=text_line)
        elif media_type == "document" and file_id:
            await bot.send_document(owner_id, document=file_id, caption=text_line)
        else:
            await bot.send_message(owner_id, text_line)


async def handle_health(request: web.Request) -> web.Response:
    return web.Response(text="OK")


async def start_web_server() -> web.AppRunner:
    app = web.Application()
    app.router.add_get("/", handle_health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.getenv("PORT", 10000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()
    return runner


async def main():
    runner = await start_web_server()
    bot = Bot(token=TOKEN)
    dp = Dispatcher()
    dp.include_router(router)
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
