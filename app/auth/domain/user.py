from __future__ import annotations

import re
from dataclasses import dataclass, field
from uuid import UUID, uuid4

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class InvalidEmail(ValueError):
    """Raised when an email address is not valid."""


class EmailAlreadyRegistered(ValueError):
    """Raised when registering an email that already has an account."""


@dataclass
class User:
    id: UUID
    email: str
    # Only the hash is ever stored; repr=False keeps it out of logs.
    password_hash: str = field(repr=False)

    @classmethod
    def register(cls, email: str, password_hash: str) -> User:
        clean_email = email.strip().lower()
        if not _EMAIL_PATTERN.match(clean_email):
            raise InvalidEmail(f"Invalid email: {email!r}")
        return cls(id=uuid4(), email=clean_email, password_hash=password_hash)
