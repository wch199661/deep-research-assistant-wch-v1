import sqlite3
from contextlib import contextmanager
from pathlib import Path

from app.core.config import get_settings


class CacheDatabase:
    def __init__(self) -> None:
        settings = get_settings()
        self.db_path = Path(settings.cache_db_path)
        self.busy_timeout_ms = settings.sqlite_busy_timeout_ms
        self._init_db()

    def _init_db(self) -> None:
        with self.connection() as conn:
            conn.execute(f"PRAGMA busy_timeout = {self.busy_timeout_ms}")
            conn.execute("PRAGMA journal_mode = WAL")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS search_cache (
                    cache_key TEXT PRIMARY KEY,
                    response_json TEXT NOT NULL,
                    created_at INTEGER NOT NULL
                )
                """
            )
            conn.commit()

    @contextmanager
    def connection(self):
        conn = sqlite3.connect(self.db_path, timeout=max(1, self.busy_timeout_ms // 1000), check_same_thread=False)
        try:
            conn.execute(f"PRAGMA busy_timeout = {self.busy_timeout_ms}")
            yield conn
        finally:
            conn.close()


cache_db = CacheDatabase()
