from __future__ import annotations

from pixelforge.ai.base import AIProvider, ConnectionStatus, http_json, normalize_url
from pixelforge.ai.credentials import CredentialStore
from pixelforge.core.errors import CredentialError, ProviderError


class OpenAICompatibleProvider(AIProvider):
    """Configurable cloud provider speaking the common `/models` + bearer-token
    convention (OpenAI, OpenRouter, Groq, Together, LM Studio, ...)."""

    def __init__(self, provider_id: str, name: str, base_url: str, model: str,
                 credentials: CredentialStore, timeout: float = 10.0) -> None:
        self.id = provider_id
        self.name = name
        self.base_url = base_url
        self.model = model
        self._credentials = credentials
        self.timeout = timeout

    def test_connection(self) -> ConnectionStatus:
        try:
            base = normalize_url(self.base_url)
            key = self._credentials.get(self.id)
        except (ProviderError, CredentialError) as exc:
            return ConnectionStatus(False, str(exc))
        if not key:
            return ConnectionStatus(False, "No API key saved for this provider.")
        try:
            data = http_json(f"{base}/models", headers={"Authorization": f"Bearer {key}"},
                             timeout=self.timeout)
        except ProviderError as exc:
            return ConnectionStatus(False, str(exc))
        items = data.get("data") if isinstance(data, dict) else None
        if not isinstance(items, list):
            return ConnectionStatus(False, "Server replied, but not with an OpenAI-style model list.")
        models = sorted(str(m["id"]) for m in items if isinstance(m, dict) and "id" in m)
        return ConnectionStatus(True, f"Connected - {len(models)} model(s) available.", models)
