import logging
from contextlib import asynccontextmanager

from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import CommandStart
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncEngine

from .config import get_settings
from .db import engine, SessionMaker
from .nl2sql import run_query

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(dp: Dispatcher, engine: AsyncEngine):
  try:
    logger.info("Bot starting up")
    yield
  finally:
    logger.info("Bot shutting down")
    await engine.dispose()


def setup_handlers(dp: Dispatcher):
  @dp.message(CommandStart())
  async def cmd_start(message: Message):
    await message.answer(
      "Привет! Отправь мне вопрос про статистику видео, а я верну одно число.\n"
      "Например:\n"
      "• Сколько всего видео есть в системе?\n"
      "• На сколько просмотров в сумме выросли все видео 28 ноября 2025?"
    )

  @dp.message(F.text)
  async def handle_query(message: Message):
    user_text = message.text.strip()
    if not user_text:
      await message.answer("Отправь текстовый вопрос.")
      return

    await message.answer("Секунду, считаю по данным...")

    try:
      async with SessionMaker() as session:
        value = await run_query(session, user_text)
    except Exception as exc:  # noqa: BLE001
      logger.exception("Error while processing user query")
      await message.answer(
        "Не получилось посчитать метрику по этому запросу.\n"
        "Попробуй переформулировать вопрос или уточнить диапазон дат."
      )
      return

    await message.answer(str(value))


def create_bot_and_dispatcher():
  settings = get_settings()
  # ИСПРАВЛЕНИЕ: используем DefaultBotProperties
  default = DefaultBotProperties(parse_mode="HTML")
  bot = Bot(token=settings.telegram_bot_token, default=default)
  dp = Dispatcher()
  setup_handlers(dp)
  return bot, dp
