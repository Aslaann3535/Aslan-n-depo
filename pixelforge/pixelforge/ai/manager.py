from __future__ import annotations

import re
import uuid
from dataclasses import dataclass

from pixelforge.ai.base import AIProvider, ConnectionStatus, TaskKind, normalize_url
from pixelforge.ai.cloud import OpenAICompatibleProvider
from pixelforge.ai.credentials import CredentialStore
from pixelforge.ai.ollama import OllamaProvider
from pixelforge.core.errors import ProviderError, ValidationError
from pixelforge.core.settings import Settings
from pixelforge.database.db import Database

OLLAMA_ID = "ollama"


@dataclass(frozen=True)
class CloudConfig:
    id: str
    name: str
    base_url: str
    model: str


class AIManager:
    """Registry of providers, secure credentials and task routing."""

    def __init__(self, db: Database, settings: Settings, credentials: CredentialStore) -> None:
        self._db = db
        self._settings = settings
        self.credentials = credentials

    # -- providers -------------------------------------------------------
    def ollama(self) -> OllamaProvider:
        return OllamaProvider(self._settings.get("ollama.base_url"),
                              timeout=self._settings.get_int("ai.timeout_seconds"))

    def cloud_configs(self) -> list[CloudConfig]:
        rows = self._db.conn.execute(
            "SELECT id, name, base_url, model FROM providers WHERE kind = 'openai' ORDER BY name COLLATE NOCASE"
        ).fetchall()
        return [CloudConfig(**dict(r)) for r in rows]

    def save_cloud(self, name: str, base_url: str, model: str, api_key: str = "",
                   provider_id: str | None = None) -> CloudConfig:
        name = name.strip()
        if not name:
            raise ValidationError("Provider name cannot be empty.")
        try:
            base_url = normalize_url(base_url)
        except ProviderError as exc:
            raise ValidationError(str(exc)) from exc
        creating = provider_id is None
        if creating:
            provider_id = f"cloud-{re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')}-{uuid.uuid4().hex[:6]}"
            if not api_key.strip():
                raise ValidationError("An API key is required for a new cloud provider.")
        if api_key.strip():
            self.credentials.set(provider_id, api_key.strip())  # raises before DB write on failure
        with self._db.conn:
            self._db.conn.execute(
                "INSERT INTO providers (id, kind, name, base_url, model) VALUES (?, 'openai', ?, ?, ?)"
                " ON CONFLICT(id) DO UPDATE SET name=excluded.name, base_url=excluded.base_url,"
                " model=excluded.model",
                (provider_id, name, base_url, model.strip()),
            )
        return CloudConfig(provider_id, name, base_url, model.strip())

    def delete_cloud(self, provider_id: str) -> None:
        with self._db.conn:
            self._db.conn.execute("DELETE FROM providers WHERE id = ?", (provider_id,))
            self._db.conn.execute("DELETE FROM settings WHERE key LIKE 'route.%' AND value = ?", (provider_id,))
        if self._settings.get("ai.default_provider") == provider_id:
            self._settings.set("ai.default_provider", OLLAMA_ID)
        self.credentials.delete(provider_id)

    def provider(self, provider_id: str) -> AIProvider:
        if provider_id == OLLAMA_ID:
            return self.ollama()
        for cfg in self.cloud_configs():
            if cfg.id == provider_id:
                return OpenAICompatibleProvider(
                    cfg.id, cfg.name, cfg.base_url, cfg.model, self.credentials,
                    timeout=self._settings.get_int("ai.timeout_seconds"))
        raise ProviderError(f"Unknown provider '{provider_id}'.")

    def all_provider_choices(self) -> list[tuple[str, str]]:
        return [(OLLAMA_ID, OllamaProvider.name)] + [(c.id, c.name) for c in self.cloud_configs()]

    # -- routing -----------------------------------------------------------
    def route(self, task: TaskKind) -> AIProvider:
        """Provider for a task: explicit route, else the default provider, else Ollama."""
        for pid in (self._settings.get(f"route.{task.value}"), self._settings.get("ai.default_provider")):
            if pid:
                try:
                    return self.provider(pid)
                except ProviderError:
                    continue
        return self.ollama()

    def set_route(self, task: TaskKind, provider_id: str) -> None:
        self.provider(provider_id)  # validates
        self._settings.set(f"route.{task.value}", provider_id)

    def test(self, provider_id: str) -> ConnectionStatus:
        try:
            return self.provider(provider_id).test_connection()
        except ProviderError as exc:
            return ConnectionStatus(False, str(exc))
