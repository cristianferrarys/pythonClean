from app.auth.domain.password import PasswordHasher


class FakePasswordHasher(PasswordHasher):
    """Adapter for tests: reversible fake hash, records every verification."""

    def __init__(self) -> None:
        self.verified_hashes: list[str | None] = []

    def hash(self, password: str) -> str:
        return f"fake-hash:{password}"

    def verify(self, password: str, password_hash: str | None) -> bool:
        self.verified_hashes.append(password_hash)
        return password_hash is not None and password_hash == self.hash(password)
