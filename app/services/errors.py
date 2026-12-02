"""Service errors exposed by API adapters."""


class ServiceUnavailableError(RuntimeError):
    """Raised when a configured external service cannot be reached."""
