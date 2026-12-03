from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from uuid import UUID

import jwt

from app.auth.domain.token_service import InvalidToken, TokenService


def _utc_now() -> datetime:
    # datetime.UTC only exists since Python 3.11; timezone.utc works on 3.10.
    return datetime.now(timezone.utc)


class JwtTokenService(TokenService):
    """Adapter: signed JWT access tokens (HS256) via PyJWT."""

    def __init__(
        self,
        secret_key: str,
        expire_minutes: int,
        algorithm: str = "HS256",
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._secret_key = secret_key
        self._expire_minutes = expire_minutes
        self._algorithm = algorithm
        self._clock = clock  # injectable so tests control issue time

    def issue(self, user_id: UUID) -> str:
        expires_at = self._clock() + timedelta(minutes=self._expire_minutes)
        claims = {"sub": str(user_id), "exp": expires_at}
        return jwt.encode(claims, self._secret_key, algorithm=self._algorithm)

    def verify(self, token: str) -> UUID:
        try:
            # An explicit algorithm list blocks "alg: none" and algorithm swaps.
            payload = jwt.decode(
                token,
                self._secret_key,
                algorithms=[self._algorithm],
                options={"require": ["exp", "sub"]},
            )
            return UUID(payload["sub"])
        except (jwt.InvalidTokenError, ValueError) as error:
            raise InvalidToken(str(error)) from error
