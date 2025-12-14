from typing import AsyncIterator

from sqlalchemy.ext.asyncio import (
  AsyncEngine,
  create_async_engine,
  AsyncSession,
  async_sessionmaker,
)

from .config import get_settings

_settings = get_settings()

engine: AsyncEngine = create_async_engine(
  _settings.database_url,
  echo=_settings.debug,
  future=True,
)

SessionMaker = async_sessionmaker(
  bind=engine,
  autoflush=False,
  expire_on_commit=False,
  class_=AsyncSession,
)


async def get_session() -> AsyncIterator[AsyncSession]:
  async with SessionMaker() as session:
    yield session
