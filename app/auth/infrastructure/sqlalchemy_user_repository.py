from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.domain.user import User
from app.auth.domain.user_repository import UserRepository
from app.auth.infrastructure.user_model import UserModel


class SqlAlchemyUserRepository(UserRepository):
    """Adapter: persists users with SQLAlchemy, mapping ORM <-> domain."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, user: User) -> None:
        # No commit here: the UnitOfWork owns the transaction.
        self._session.merge(_to_model(user))

    def find_by_id(self, user_id: UUID) -> User | None:
        model = self._session.get(UserModel, user_id)
        return _to_domain(model) if model else None

    def find_by_email(self, email: str) -> User | None:
        model = self._session.scalars(
            select(UserModel).where(UserModel.email == email)
        ).one_or_none()
        return _to_domain(model) if model else None


def _to_model(user: User) -> UserModel:
    return UserModel(id=user.id, email=user.email, password_hash=user.password_hash)


def _to_domain(model: UserModel) -> User:
    return User(id=model.id, email=model.email, password_hash=model.password_hash)
