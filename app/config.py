import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
  telegram_bot_token: str
  database_url: str
  openai_api_key: str
  openai_model: str = "gpt-4o-mini"  # или другой, который выберешь
  debug: bool = bool(os.getenv("DEBUG", "0") == "1")


def get_settings() -> Settings:
  return Settings(
    telegram_bot_token=os.environ["TELEGRAM_BOT_TOKEN"],
    database_url=os.environ.get(
      "DATABASE_URL",
      "postgresql+asyncpg://videos_user:videos_password@localhost:5432/videos",
    ),
    openai_api_key=os.environ["OPENAI_API_KEY"],
  )
