import pytest

from app.auth.domain.password import WeakPassword, ensure_strong_password
from app.auth.domain.user import InvalidEmail, User


def test_register_normalizes_email():
    user = User.register(email="  Ada@Example.COM ", password_hash="hashed")

    assert user.email == "ada@example.com"
    assert user.password_hash == "hashed"
    assert user.id is not None


@pytest.mark.parametrize("email", ["", "   ", "no-at-sign", "@example.com", "ada@", "ada@example"])
def test_register_rejects_invalid_email(email):
    with pytest.raises(InvalidEmail):
        User.register(email=email, password_hash="hashed")


def test_user_repr_never_exposes_the_password_hash():
    user = User.register(email="ada@example.com", password_hash="secret-hash")

    assert "secret-hash" not in repr(user)


def test_strong_password_is_accepted():
    ensure_strong_password("long-enough")


@pytest.mark.parametrize("password", ["", "short", "1234567"])
def test_short_password_is_rejected(password):
    with pytest.raises(WeakPassword):
        ensure_strong_password(password)
