from pwdlib import PasswordHash

from app.auth.domain.password import PasswordHasher


class Argon2PasswordHasher(PasswordHasher):
    """Adapter: Argon2 hashing via pwdlib (recommended by FastAPI docs)."""

    def __init__(self) -> None:
        self._password_hash = PasswordHash.recommended()
        # Real hash used to burn the same CPU time when the user is unknown.
        self._dummy_hash = self._password_hash.hash("timing-attack-dummy")

    def hash(self, password: str) -> str:
        return self._password_hash.hash(password)

    def verify(self, password: str, password_hash: str | None) -> bool:
        if password_hash is None:
            self._password_hash.verify(password, self._dummy_hash)
            return False
        return self._password_hash.verify(password, password_hash)
