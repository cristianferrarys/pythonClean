import pytest

from app.auth.domain.password import PasswordHasher
from app.auth.infrastructure.argon2_password_hasher import Argon2PasswordHasher


@pytest.fixture(scope="module")
def hasher():
    return Argon2PasswordHasher()


def test_is_a_password_hasher(hasher):
    assert isinstance(hasher, PasswordHasher)


def test_hash_is_argon2_and_not_the_plain_password(hasher):
    password_hash = hasher.hash("correct-horse")

    assert password_hash.startswith("$argon2")
    assert "correct-horse" not in password_hash


def test_same_password_produces_different_hashes(hasher):
    assert hasher.hash("correct-horse") != hasher.hash("correct-horse")


def test_verify_accepts_right_password_and_rejects_wrong_one(hasher):
    password_hash = hasher.hash("correct-horse")

    assert hasher.verify("correct-horse", password_hash) is True
    assert hasher.verify("wrong-horse", password_hash) is False


def test_verify_without_hash_returns_false(hasher):
    assert hasher.verify("correct-horse", None) is False
