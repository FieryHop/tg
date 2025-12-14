import asyncio
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from .db import SessionMaker

BATCH_SIZE = 1000


def _parse_uuid(value: str) -> uuid.UUID:
    """Безопасный парсинг UUID из строки."""
    return uuid.UUID(value)


def _parse_datetime(value: str) -> datetime:
    """Парсит ISO строку в datetime."""
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def _prepare_video_row(obj: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": _parse_uuid(obj["id"]),
        "creator_id": _parse_uuid(obj["creator_id"]),
        "video_created_at": _parse_datetime(obj["video_created_at"]),
        "views_count": obj["views_count"],
        "likes_count": obj["likes_count"],
        "comments_count": obj["comments_count"],
        "reports_count": obj["reports_count"],
        "created_at": _parse_datetime(obj["created_at"]),
        "updated_at": _parse_datetime(obj["updated_at"]),
    }


def _prepare_snapshot_rows(
        video_id: uuid.UUID,
        snapshots: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for snap in snapshots:
        rows.append(
            {
                "id": _parse_uuid(snap["id"]),
                "video_id": video_id,
                "views_count": snap["views_count"],
                "likes_count": snap["likes_count"],
                "comments_count": snap["comments_count"],
                "reports_count": snap["reports_count"],
                "delta_views_count": snap["delta_views_count"],
                "delta_likes_count": snap["delta_likes_count"],
                "delta_comments_count": snap["delta_comments_count"],
                "delta_reports_count": snap["delta_reports_count"],
                "created_at": _parse_datetime(snap["created_at"]),
                "updated_at": _parse_datetime(snap["updated_at"]),
            }
        )
    return rows


async def _insert_videos(session: AsyncSession, rows: List[Dict[str, Any]]):
    if not rows:
        return
    stmt = text(
        """
        INSERT INTO videos (
          id, creator_id, video_created_at,
          views_count, likes_count, comments_count, reports_count,
          created_at, updated_at
        )
        VALUES (
          :id, :creator_id, :video_created_at,
          :views_count, :likes_count, :comments_count, :reports_count,
          :created_at, :updated_at
        )
        ON CONFLICT (id) DO NOTHING
        """
    )
    await session.execute(stmt, rows)


async def _insert_snapshots(session: AsyncSession, rows: List[Dict[str, Any]]):
    if not rows:
        return
    stmt = text(
        """
        INSERT INTO video_snapshots (
          id, video_id,
          views_count, likes_count, comments_count, reports_count,
          delta_views_count, delta_likes_count, delta_comments_count, delta_reports_count,
          created_at, updated_at
        )
        VALUES (
          :id, :video_id,
          :views_count, :likes_count, :comments_count, :reports_count,
          :delta_views_count, :delta_likes_count, :delta_comments_count, :delta_reports_count,
          :created_at, :updated_at
        )
        ON CONFLICT (id) DO NOTHING
        """
    )
    await session.execute(stmt, rows)


async def load_json(json_path: Path):
    """Сначала загружает ВСЕ видео, потом ВСЕ снапшоты."""
    data = json.loads(json_path.read_text(encoding="utf-8"))

    videos_list = data.get("videos")
    if not videos_list:
        raise ValueError("В JSON не найден ключ 'videos' или он пустой")

    print(f"Загружаем {len(videos_list)} видео...")

    async with SessionMaker() as session:
        # ШАГ 1: Собираем и вставляем ВСЕ видео
        all_videos: List[Dict[str, Any]] = []
        all_snapshots: List[Dict[str, Any]] = []

        print("Собираем данные...")
        for i, obj in enumerate(videos_list):
            video_row = _prepare_video_row(obj)
            all_videos.append(video_row)

            snaps = obj.get("snapshots", [])
            all_snapshots.extend(_prepare_snapshot_rows(video_row["id"], snaps))

            if (i + 1) % 100 == 0:
                print(f"Обработано {i + 1}/{len(videos_list)} видео")

        print(f"Вставляем {len(all_videos)} видео батчами...")

        # Вставляем видео батчами
        for i in range(0, len(all_videos), BATCH_SIZE):
            batch = all_videos[i:i + BATCH_SIZE]
            await _insert_videos(session, batch)
            await session.commit()
            print(f"Вставлено видео {i + len(batch)}/{len(all_videos)}")

        # ШАГ 2: Вставляем ВСЕ снапшоты батчами
        print(f"Вставляем {len(all_snapshots)} снапшотов батчами...")
        for i in range(0, len(all_snapshots), BATCH_SIZE):
            batch = all_snapshots[i:i + BATCH_SIZE]
            await _insert_snapshots(session, batch)
            await session.commit()
            print(f"Вставлено снапшотов {i + len(batch)}/{len(all_snapshots)}")

        print(f"✅ Загрузка завершена! {len(all_videos)} видео, {len(all_snapshots)} снапшотов")


async def main():
    json_path = Path("videos.json")
    if not json_path.exists():
        raise FileNotFoundError(
            "Файл videos.json не найден в корне проекта. "
            "Скачай с Google Drive и положи рядом с docker-compose.yml"
        )
    await load_json(json_path)


if __name__ == "__main__":
    asyncio.run(main())
