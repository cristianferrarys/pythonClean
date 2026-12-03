from abc import ABC, abstractmethod

MIN_PASSWORD_LENGTH = 8


class WeakPassword(ValueError):
    """Raised when a password does not meet the password policy."""


class InvalidCredentials(Exception):
    """Raised when email/password do not match. Never says which one failed."""


def ensure_strong_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise WeakPassword(
            f"Password must have at least {MIN_PASSWORD_LENGTH} characters"
        )


class PasswordHasher(ABC):
    """Port: one-way password hashing (like Spring's PasswordEncoder)."""

    @abstractmethod
    def hash(self, password: str) -> str: ...

    @abstractmethod
    def verify(self, password: str, password_hash: str | None) -> bool:
        """Check a password against a hash.

        With password_hash=None (unknown user) it must still spend the same
        time as a real check and return False, to prevent timing attacks that
        reveal which emails are registered.
        """
