from __future__ import annotations

import logging
from typing import Optional

from openai import AsyncOpenAI
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from .config import get_settings

logger = logging.getLogger(__name__)

_settings = get_settings()
_client = AsyncOpenAI(api_key=_settings.openai_api_key)


SYSTEM_PROMPT = """
Ты — помощник для преобразования запросов на русском языке в SQL-запросы для PostgreSQL.
Твоя задача: по тексту вопроса пользователя СГЕНЕРИРОВАТЬ ОДИН SQL-запрос,
который вернёт ОДНО ЧИСЛО в одном столбце.

ВАЖНО:
- Пиши только SQL, без комментариев, без пояснений.
- Не используй несколько выражений, только один SELECT.
- Не используй DDL и DML (никаких CREATE, DROP, INSERT, UPDATE, DELETE).
- Не используй подстановку параметров, все значения (даты, числа) должны быть в самом SQL.
- Всегда давай понятные алиасы столбцам, но результат должен содержать ровно один столбец и одну строку.

ПРАВИЛА ДЛЯ ДАТ (ОБЯЗАТЕЛЬНО!):
1. Словесные даты («28 ноября 2025») → ISO: '2025-11-28 00:00:00+00'
2. «с 1 по 5 ноября 2025 включительно» → 
   >= '2025-11-01 00:00:00+00' AND < '2025-11-06 00:00:00+00'
3. День: «28 ноября 2025» → >= '2025-11-28 00:00:00+00' AND < '2025-11-29 00:00:00+00'

ТАБЛИЦА ДАТ:
ноябрь → 11, декабрь → 12, октябрь → 10
1-е → 01, 5-е → 05

ПРИМЕРЫ ДАТ:
• «28 ноября 2025» → '2025-11-28 00:00:00+00'
• «с 1 по 5 ноября 2025» → >= '2025-11-01 00:00:00+00' AND < '2025-11-06 00:00:00+00'

СХЕМА ДАННЫХ:

Таблица videos — итоговая статистика по ролику:
- id UUID PRIMARY KEY — идентификатор видео.
- creator_id UUID — идентификатор креатора.
- video_created_at TIMESTAMPTZ — дата и время публикации видео.
- views_count BIGINT — финальное количество просмотров.
- likes_count BIGINT — финальное количество лайков.
- comments_count BIGINT — финальное количество комментариев.
- reports_count BIGINT — финальное количество жалоб.
- created_at TIMESTAMPTZ — служебное поле, когда запись о видео создана в нашей системе.
- updated_at TIMESTAMPTZ — служебное поле, когда запись о видео обновлена.

Таблица video_snapshots — почасовые замеры по ролику:
- id BIGINT PRIMARY KEY — идентификатор снапшота.
- video_id BIGINT — ссылка на videos.id.
- views_count BIGINT — текущее количество просмотров на момент замера.
- likes_count BIGINT — текущее количество лайков на момент замера.
- comments_count BIGINT — текущее количество комментариев на момент замера.
- reports_count BIGINT — текущее количество жалоб на момент замера.
- delta_views_count BIGINT — прирост просмотров с прошлого замера.
- delta_likes_count BIGINT — прирост лайков с прошлого замера.
- delta_comments_count BIGINT — прирост комментариев с прошлого замера.
- delta_reports_count BIGINT — прирост жалоб с прошлого замера.
- created_at TIMESTAMPTZ — время замера (раз в час).
- updated_at TIMESTAMPTZ — служебное поле.

ОСОБЕННОСТИ ДАТ:
- Все даты хранятся в формате TIMESTAMPTZ.
- Если в запросе речь идёт «за всё время» — используй все доступные записи без фильтрации по дате.
- Если пользователь говорит «с 1 ноября 2025 по 5 ноября 2025 включительно» —
  используй фильтр вида:
    created_at >= '2025-11-01 00:00:00+00' AND created_at < '2025-11-06 00:00:00+00'
  (то есть правая граница не включительно, на следующий день).

ПРИМЕРЫ:

1) Вопрос: «Сколько всего видео есть в системе?»
   Ответ: SELECT COUNT(*) AS value FROM videos;

2) Вопрос: «Сколько видео у креатора с id 123 вышло с 1 ноября 2025 по 5 ноября 2025 включительно?»
   Нужно считать по дате публикации видео (video_created_at).
   Пример:
   SELECT COUNT(*) AS value
   FROM videos
   WHERE creator_id = 123
     AND video_created_at >= '2025-11-01 00:00:00+00'
     AND video_created_at < '2025-11-06 00:00:00+00';

3) Вопрос: «Сколько видео набрало больше 100000 просмотров за всё время?»
   Используем поле views_count:
   SELECT COUNT(*) AS value
   FROM videos
   WHERE views_count > 100000;

4) Вопрос: «На сколько просмотров в сумме выросли все видео 28 ноября 2025?»
   Используем сумму delta_views_count из video_snapshots за этот день (по created_at):
   SELECT COALESCE(SUM(delta_views_count), 0) AS value
   FROM video_snapshots
   WHERE created_at >= '2025-11-28 00:00:00+00'
     AND created_at < '2025-11-29 00:00:00+00';

5) Вопрос: «Сколько разных видео получали новые просмотры 27 ноября 2025?»
   Значит, интересуют снапшоты, где delta_views_count > 0 в этот день:
   SELECT COUNT(DISTINCT video_id) AS value
   FROM video_snapshots
   WHERE created_at >= '2025-11-27 00:00:00+00'
     AND created_at < '2025-11-28 00:00:00+00'
     AND delta_views_count > 0;

ОБЩИЕ ПРАВИЛА:
- Если явно говорится про «выросли просмотры/лайки/комментарии/жалобы за какой-то день/период» —
  используй соответствующие delta_* поля из video_snapshots и фильтр по created_at.
- Если говорится про «сколько видео набрало X просмотров» — используй views_count из videos.
- Всегда возвращай одно число: COUNT, SUM, COALESCE(SUM(...), 0) и т.п.
- Никогда не возвращай сырые строки с деталями видео или снапшотов.
- Не используй LIMIT, ORDER BY, GROUP BY, если они не нужны для подсчёта одного числа.
- Всегда возвращай SQL, который можно выполнить как один SELECT и получить ровно одну строку и один столбец.
"""

async def build_sql_from_text(user_text: str) -> str:
  """
  Получает SQL-строку от модели.
  """
  response = await _client.chat.completions.create(
    model=_settings.openai_model,
    temperature=0,
    messages=[
      {"role": "system", "content": SYSTEM_PROMPT},
      {"role": "user", "content": user_text},
    ],
  )
  sql = response.choices[0].message.content.strip()
  # На всякий случай убираем возможные обрамляющие ```
  if sql.startswith("```"):
      sql = sql.strip("`")
      # после trim остаётся что-то вроде "sql\nSELECT ..."
      if "\n" in sql:
          _, _, rest = sql.partition("\n")
          sql = rest.strip()
  logger.debug("Generated SQL: %s", sql)
  return sql

async def execute_sql_and_get_number(
  session: AsyncSession,
  sql: str,
) -> Optional[int]:
  """
  Выполняет SQL и возвращает одно числовое значение.
  Если строк нет, возвращает 0.
  """
  try:
    result = await session.execute(text(sql))
  except Exception as exc:  # noqa: BLE001
    logger.exception("SQL execution error")
    raise RuntimeError(f"Ошибка выполнения SQL: {exc}") from exc

  row = result.one_or_none()
  if row is None:
    return 0

  # ИСПРАВЛЕНИЕ: row[0] может быть кортежем (358,), берём row[0][0]
  value = row[0]
  if isinstance(value, tuple):
    value = value[0]

  if value is None:
    return 0

  try:
    return int(value)
  except (TypeError, ValueError):
    # Если модель вернула нецелое, пробуем float
    try:
      return int(float(value))
    except Exception:  # noqa: BLE001
      raise RuntimeError(
        f"Ожидалось одно числовое значение, получено: {value!r}"
      )


async def run_query(
  session: AsyncSession,
  user_text: str,
) -> int:
  """
  Основная точка входа: текст → SQL → одно число.
  """
  sql = await build_sql_from_text(user_text)
  value = await execute_sql_and_get_number(session, sql)
  return value
