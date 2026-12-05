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
            data={"business_connection_
