from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID

from app.auth.domain.user import User


class UserRepository(ABC):
    """Port: persistence for users (like Spring's UserDetailsService source)."""

    @abstractmethod
    def save(self, user: User) -> None: ...

    @abstractmethod
    def find_by_id(self, user_id: UUID) -> User | None: ...

    @abstractmethod
    def find_by_email(self, email: str) -> User | None:
        """Lookup by an already-normalized (lowercase) email."""
