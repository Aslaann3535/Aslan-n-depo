from __future__ import annotations

from pixelforge.ai.base import AIProvider, ConnectionStatus, http_json, normalize_url
from pixelforge.core.errors import ProviderError


class OllamaProvider(AIProvider):
    id = "ollama"
    name = "Ollama (local)"

    def __init__(self, base_url: str, timeout: float = 10.0) -> None:
        self.base_url = base_url
        self.timeout = timeout

    def test_connection(self) -> ConnectionStatus:
        try:
            base = normalize_url(self.base_url)
            tags = http_json(f"{base}/api/tags", timeout=self.timeout)
        except ProviderError as exc:
            return ConnectionStatus(False, str(exc))
        if not isinstance(tags, dict) or not isinstance(tags.get("models"), list):
            return ConnectionStatus(False, "Server responded, but it does not look like Ollama.")
        models = sorted(m["name"] for m in tags["models"] if isinstance(m, dict) and "name" in m)

        version = ""
        try:
            data = http_json(f"{base}/api/version", timeout=self.timeout)
            if isinstance(data, dict):
                version = str(data.get("version", ""))
        except ProviderError:
            pass  # version is informational only

        label = f"Connected to Ollama {version}".strip()
        if models:
            return ConnectionStatus(True, f"{label} - {len(models)} model(s) available.", models, version)
        return ConnectionStatus(
            True, f"{label} - no models installed. Run `ollama pull <model>`.", [], version
        )
