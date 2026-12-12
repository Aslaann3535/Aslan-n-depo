from __future__ import annotations

from pixelforge.core.errors import CredentialError

SERVICE = "PixelForge"


class CredentialStore:
    """API keys live in the OS credential vault (Windows Credential Manager), never in
    the database, settings or source code."""

    def _kr(self):
        try:
            import keyring
            return keyring
        except ImportError as exc:  # pragma: no cover
            raise CredentialError("The 'keyring' package is not installed.") from exc

    def get(self, provider_id: str) -> str | None:
        kr = self._kr()
        try:
            return kr.get_password(SERVICE, provider_id)
        except Exception as exc:
            raise CredentialError(f"Secure credential storage is unavailable: {exc}") from exc

    def set(self, provider_id: str, secret: str) -> None:
        kr = self._kr()
        try:
            kr.set_password(SERVICE, provider_id, secret)
        except Exception as exc:
            raise CredentialError(
                f"Could not save the key to secure storage ({exc}). The key was NOT saved."
            ) from exc

    def delete(self, provider_id: str) -> None:
        kr = self._kr()
        try:
            kr.delete_password(SERVICE, provider_id)
        except Exception as exc:
            if exc.__class__.__name__ == "PasswordDeleteError":
                return  # nothing stored
            raise CredentialError(f"Could not remove the key: {exc}") from exc

    def has(self, provider_id: str) -> bool:
        try:
            return bool(self.get(provider_id))
        except CredentialError:
            return False
