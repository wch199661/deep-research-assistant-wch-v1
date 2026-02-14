import hashlib
import json
import logging
import sqlite3
import time
from typing import Any

from app.core.config import get_settings
from app.core.database import cache_db

logger = logging.getLogger(__name__)


class CacheService:
    def __init__(self) -> None:
        settings = get_settings()
        self.max_retries = settings.cache_max_retries
        self.retry_base_delay = settings.cache_retry_base_delay_seconds

    def build_key(self, payload: dict[str, Any]) -> str:
        text = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def get(self, cache_key: str, ttl_seconds: int = 24 * 3600) -> dict[str, Any] | None:
        for attempt in range(self.max_retries):
            try:
                with cache_db.connection() as conn:
                    row = conn.execute(
                        "SELECT response_json, created_at FROM search_cache WHERE cache_key = ?",
                        (cache_key,),
                    ).fetchone()
                if not row:
                    return None

                response_json, created_at = row
                if time.time() - created_at > ttl_seconds:
                    self.delete(cache_key)
                    return None
                return json.loads(response_json)
            except sqlite3.OperationalError as exc:
                locked = "locked" in str(exc).lower()
                if locked and attempt < self.max_retries - 1:
                    time.sleep(self.retry_base_delay * (2**attempt))
                    continue
                logger.warning("Cache get failed: %s", exc)
                return None

        return None

    def set(self, cache_key: str, payload: dict[str, Any]) -> None:
        for attempt in range(self.max_retries):
            try:
                with cache_db.connection() as conn:
                    conn.execute(
                        """
                        INSERT INTO search_cache(cache_key, response_json, created_at)
                        VALUES (?, ?, ?)
                        ON CONFLICT(cache_key) DO UPDATE SET
                            response_json = excluded.response_json,
                            created_at = excluded.created_at
                        """,
                        (cache_key, json.dumps(payload, ensure_ascii=False), int(time.time())),
                    )
                    conn.commit()
                return
            except sqlite3.OperationalError as exc:
                locked = "locked" in str(exc).lower()
                if locked and attempt < self.max_retries - 1:
                    time.sleep(self.retry_base_delay * (2**attempt))
                    continue
                logger.warning("Cache set failed: %s", exc)
                return

    def delete(self, cache_key: str) -> None:
        try:
            with cache_db.connection() as conn:
                conn.execute("DELETE FROM search_cache WHERE cache_key = ?", (cache_key,))
                conn.commit()
        except sqlite3.OperationalError as exc:
            logger.warning("Cache delete failed: %s", exc)
