class PixelForgeError(Exception):
    """Base class for errors whose message is safe to show to the user."""


class ValidationError(PixelForgeError):
    pass


class DuplicateProjectError(PixelForgeError):
    pass


class ProviderError(PixelForgeError):
    pass


class CredentialError(PixelForgeError):
    pass
