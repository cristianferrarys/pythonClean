from abc import ABC, abstractmethod
from uuid import UUID


class InvalidToken(Exception):
    """Raised when an access token is malformed, tampered with or expired."""


class TokenService(ABC):
    """Port: issues and verifies access tokens. JWT is an adapter detail."""

    @abstractmethod
    def issue(self, user_id: UUID) -> str: ...

    @abstractmethod
    def verify(self, token: str) -> UUID:
        """Return the user id inside a valid token or raise InvalidToken."""
