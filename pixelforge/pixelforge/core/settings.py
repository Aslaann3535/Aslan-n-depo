from __future__ import annotations

from pixelforge.database.db import Database

DEFAULTS: dict[str, str] = {
    "ollama.base_url": "http://localhost:11434",
    "ollama.model": "",
    "ai.timeout_seconds": "30",
    "ai.default_provider": "ollama",
}


class Settings:
    """Persistent key/value settings stored in SQLite."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def get(self, key: str, default: str | None = None) -> str:
        row = self._db.conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        if row is not None:
            return row["value"]
        if default is not None:
            return default
        return DEFAULTS.get(key, "")

    def set(self, key: str, value: str) -> None:
        with self._db.conn:
            self._db.conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?)"
                " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )

    def get_int(self, key: str) -> int:
        try:
            return int(self.get(key))
        except ValueError:
            return int(DEFAULTS[key])
