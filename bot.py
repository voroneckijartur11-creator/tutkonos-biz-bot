import asyncio
import os
import sqlite3
from aiogram import Bot, Dispatcher, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    BusinessConnection,
    BusinessMessagesDeleted,
    Message,
)

TOKEN = os.getenv("BOT_TOKEN", "9256840215:AAEDsTWWYaf0qGr72WTDSJ9gcNJFKqdE4PE")

conn = sqlite3.connect("business_bot.db")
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
    raw = await bot.session(
        bot,
        method_name="getBusinessConnection",
        data={"business_connection_id": conn_id},
    )
    if isinstance(raw, dict):
        return raw.get("user", {}).get("id")
    return None


@router.message(CommandStart())
async def cmd_start(message: Message):
    await message.answer(
        "Бот запущений і готовий
        
