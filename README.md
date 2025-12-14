# Telegram бот: аналитика видео (NL → SQL)

Telegram-бот для аналитики статистики видео-креаторов. Принимает запросы на **русском естественном языке** и возвращает **одно число**.

[![Python](https://img.shields.io/badge/Python-3.11-blue.svg)](https://www.python.org/)
[![aiogram](https://img.shields.io/badge/aiogram-3.13-green.svg)](https://aiogram.dev/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-purple.svg)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Docker-ready-blue.svg)](https://www.docker.com/)

## 🎯 Возможности

Бот понимает запросы вида:
- `Сколько всего видео есть в системе?` → **358**
- `Сколько видео у креатора с id aca1061a9d324ecf8c3fa2bb32d7be63 вышло с 1 ноября 2025 по 5 ноября 2025?`
- `Сколько видео набрало больше 100000 просмотров за всё время?`
- `На сколько просмотров в сумме выросли все видео 28 ноября 2025?`
- `Сколько разных видео получали новые просмотры 27 ноября 2025?`

## 🏗️ Архитектура

┌─────────────────┐ ┌──────────────┐ ┌──────────────┐
│ Telegram Bot │───▶│ OpenAI LLM │───▶│ PostgreSQL │
│ (aiogram) │ │ (NL → SQL) │ │ (videos + │
└─────────────────┘ └──────────────┘ │ snapshots) │
└──────────────┘



**NL → SQL процесс:**
1. Пользователь → текст на русском
2. **OpenAI GPT-4o-mini** → SQL-запрос (по детальному промпту)
3. **PostgreSQL** → выполнение SQL → одно число
4. Бот → ответ пользователю

## 📦 Структура проекта


├── docker-compose.yml # Postgres + Bot\
├── Dockerfile # Образ бота\
├── init.sql # Схема БД (авто-применяется)\
├── app/\
│ ├── config.py # Настройки (.env)\
│ ├── db.py # SQLAlchemy async\
│ ├── bot.py # aiogram handlers\
│ ├── nl2sql.py # OpenAI + SQL execution\
│ ├── json_loader.py # Загрузка videos.json\
│ └── schema.sql # Схема таблиц (запасная)\
├── main.py # Точка входа\
├── requirements.txt # Зависимости\
└── README.md


## 🚀 Быстрый старт (Docker)

### 1. Подготовка
Скачай videos.json из Google Drive в корень проекта\
Создай .env\
echo "TELEGRAM_BOT_TOKEN=your_bot_token" > .env\
echo "OPENAI_API_KEY=sk-your_openai_key" >> .env


### 2. Запуск
docker compose up --build -d


### 3. Загрузка данных (один раз)
docker compose exec bot python -m app.json_loader


**Готово!** Бот `@video_Test1bot` отвечает на запросы.

## 🛠️ Локальная разработка

Postgres (локально)
docker compose up db -d

Python deps
pip install -r requirements.txt

Схема + данные
python -m app.json_loader

Бот
python -m main


## 📊 База данных

**videos** (358 записей):
id UUID PRIMARY KEY\
creator_id UUID\
video_created_at TIMESTAMPTZ\
views_count BIGINT, likes_count BIGINT, comments_count BIGINT, reports_count BIGINT\
created_at, updated_at TIMESTAMPTZ


**video_snapshots** (35,946 записей):
id UUID PRIMARY KEY\
video_id UUID → videos(id)\
views_count, likes_count, ... BIGINT\
delta_views_count, delta_likes_count, ... BIGINT (приросты)\
created_at TIMESTAMPTZ (почасовые замеры)

**Индексы:** creator_id, views_count, created_at, video_id+created_at

## 🤖 NL → SQL (подход)

**Детальный промпт** в `app/nl2sql.py` содержит:
- Полную схему таблиц с типами
- Правила парсинга дат («28 ноября 2025» → `'2025-11-28 00:00:00+00'`)
- 4 примера типовых запросов
- Жёсткие ограничения: **только один SELECT**, **AS value**, **без DDL/DML**

**Пример работы:**
Запрос: "На сколько просмотров выросли видео 28 ноября?"
SQL: SELECT COALESCE(SUM(delta_views_count), 0) AS value
FROM video_snapshots
WHERE created_at >= '2025-11-28 00:00:00+00'
AND created_at < '2025-11-29 00:00:00+00'
Результат: 123456


## 🔧 Переменные окружения (.env)

TELEGRAM_BOT_TOKEN=123456:ABC-DEF1234ghIkl-zyx57W2v1u123ew11\
OPENAI_API_KEY=sk-proj-abc123def456ghi789jkl012mno345pqr678\
DEBUG=1

## 🧪 Тестирование

Количество записей\
- docker compose exec db psql -U videos_user -d videos -c "SELECT COUNT() FROM videos;"\
- docker compose exec db psql -U videos_user -d videos -c "SELECT COUNT() FROM video_snapshots;"

Логи бота\

- docker compose logs bot -f



## 📈 Производительность

- **358 видео**, **35,946 снапшотов**
- **~100ms** на NL → SQL (OpenAI GPT-4o-mini)
- **~10ms** SQL execution
- **Общий ответ: <1s**

## 🔒 Безопасность

- `.env` в `.gitignore`
- `videos.json` в `.gitignore` (40MB+)
- Rate limiting через OpenAI
- SQL injection protection (prepared statements)
