from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from app.auth.domain.user import User


class RegisterRequest(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    """Public view of a user: never includes password data."""

    id: UUID
    email: str

    @classmethod
    def from_domain(cls, user: User) -> UserResponse:
        return cls(id=user.id, email=user.email)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
