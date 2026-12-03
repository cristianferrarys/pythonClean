from __future__ import annotations

from uuid import UUID

from app.auth.domain.user import User
from app.auth.domain.user_repository import UserRepository


class InMemoryUserRepository(UserRepository):
    """Adapter: stores users in a dict. Useful for tests and prototyping."""

    def __init__(self) -> None:
        self._users: dict[UUID, User] = {}

    def save(self, user: User) -> None:
        self._users[user.id] = user

    def find_by_id(self, user_id: UUID) -> User | None:
        return self._users.get(user_id)

    def find_by_email(self, email: str) -> User | None:
        return next((user for user in self._users.values() if user.email == email), None)
