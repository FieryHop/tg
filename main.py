import asyncio
import logging

from aiogram import Dispatcher

from app.bot import create_bot_and_dispatcher, lifespan
from app.db import engine

logging.basicConfig(
  level=logging.INFO,
  format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def main():
  bot, dp = create_bot_and_dispatcher()
  logger.info("Starting polling")
  async with lifespan(dp, engine):
    await dp.start_polling(bot)


if __name__ == "__main__":
  asyncio.run(main())
