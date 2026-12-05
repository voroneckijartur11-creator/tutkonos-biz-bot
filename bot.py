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
cur.execute(
    """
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
    """
)
conn.commit()

router = Router()


def extract_media(msg: Message) -> tuple[str | None, str | None]:
    if msg.photo:
        return "photo", msg.photo[-1].file_id
    if msg.video
