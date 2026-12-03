from uuid import UUID

from app.auth.domain.token_service import InvalidToken, TokenService

_PREFIX = "fake-token:"


class FakeTokenService(TokenService):
    """Adapter for tests: readable, unsigned tokens."""

    def issue(self, user_id: UUID) -> str:
        return f"{_PREFIX}{user_id}"

    def verify(self, token: str) -> UUID:
        if not token.startswith(_PREFIX):
            raise InvalidToken("Not a fake token")
        try:
            return UUID(token.removeprefix(_PREFIX))
        except ValueError as error:
            raise InvalidToken("Malformed fake token") from error
