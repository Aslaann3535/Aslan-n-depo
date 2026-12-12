from __future__ import annotations

import json
import urllib.error
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum

from pixelforge.core.errors import ProviderError


class TaskKind(str, Enum):
    CHARACTER = "character"
    WORLD = "world"
    STORY = "story"
    ENEMY = "enemy"
    ASSET = "asset"


@dataclass(frozen=True)
class ConnectionStatus:
    ok: bool
    message: str
    models: list[str] = field(default_factory=list)
    detail: str = ""


class AIProvider(ABC):
    """A text-generation backend. Implementations must not block forever."""

    id: str
    name: str

    @abstractmethod
    def test_connection(self) -> ConnectionStatus: ...


def http_json(url: str, *, headers: dict[str, str] | None = None, timeout: float = 10.0) -> object:
    """GET a URL and decode JSON, translating failures to ProviderError."""
    request = urllib.request.Request(url, headers={"Accept": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:  # noqa: S310 - http(s) validated by callers
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise ProviderError(f"Authentication failed (HTTP {exc.code}). Check the API key.") from exc
        if exc.code == 404:
            raise ProviderError("Endpoint not found (HTTP 404). Check the base URL.") from exc
        raise ProviderError(f"Server returned HTTP {exc.code}.") from exc
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        if isinstance(reason, TimeoutError):
            raise ProviderError(f"Connection timed out after {timeout:g}s.") from exc
        raise ProviderError(f"Cannot reach server: {reason}") from exc
    except TimeoutError as exc:
        raise ProviderError(f"Connection timed out after {timeout:g}s.") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ProviderError("Server replied, but not with valid JSON. Is this the right URL?") from exc
    except ValueError as exc:
        raise ProviderError(f"Invalid URL: {exc}") from exc


def normalize_url(url: str) -> str:
    url = url.strip().rstrip("/")
    if not url.lower().startswith(("http://", "https://")):
        raise ProviderError("URL must start with http:// or https://")
    return url
