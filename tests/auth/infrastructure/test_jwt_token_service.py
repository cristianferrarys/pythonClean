from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
import pytest

from app.auth.domain.token_service import InvalidToken, TokenService
from app.auth.infrastructure.jwt_token_service import JwtTokenService

SECRET = "test-secret-key-with-at-least-32-bytes!"
NOW = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def _service(secret=SECRET, now=NOW, expire_minutes=30) -> JwtTokenService:
    return JwtTokenService(
        secret_key=secret, expire_minutes=expire_minutes, clock=lambda: now
    )


def test_is_a_token_service():
    assert isinstance(_service(), TokenService)


def test_issued_token_verifies_back_to_the_user_id():
    user_id = uuid4()
    service = _service(now=datetime.now(timezone.utc))

    assert service.verify(service.issue(user_id)) == user_id


def test_token_contains_subject_and_expiration():
    user_id = uuid4()

    payload = jwt.decode(
        _service().issue(user_id), SECRET, algorithms=["HS256"], options={"verify_exp": False}
    )

    assert payload["sub"] == str(user_id)
    assert payload["exp"] == int((NOW + timedelta(minutes=30)).timestamp())


def test_expired_token_is_rejected():
    issued_long_ago = _service(now=datetime.now(timezone.utc) - timedelta(hours=1))
    token = issued_long_ago.issue(uuid4())

    with pytest.raises(InvalidToken):
        _service(now=datetime.now(timezone.utc)).verify(token)


def test_token_signed_with_another_secret_is_rejected():
    forged = _service(secret="another-secret-key-with-32-bytes-or-more").issue(uuid4())

    with pytest.raises(InvalidToken):
        _service().verify(forged)


def test_tampered_token_is_rejected():
    service = _service(now=datetime.now(timezone.utc))
    header, payload, signature = service.issue(uuid4()).split(".")

    with pytest.raises(InvalidToken):
        service.verify(f"{header}.{payload}x.{signature}")


def test_unsigned_alg_none_token_is_rejected():
    unsigned = jwt.encode({"sub": str(uuid4())}, key=None, algorithm="none")

    with pytest.raises(InvalidToken):
        _service().verify(unsigned)


@pytest.mark.parametrize("claims", [{}, {"sub": "not-a-uuid"}])
def test_token_without_valid_subject_is_rejected(claims):
    exp = datetime.now(timezone.utc) + timedelta(minutes=5)
    token = jwt.encode({**claims, "exp": exp}, SECRET, algorithm="HS256")

    with pytest.raises(InvalidToken):
        _service().verify(token)


def test_garbage_is_rejected():
    with pytest.raises(InvalidToken):
        _service().verify("not.a.jwt")
