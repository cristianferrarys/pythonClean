import pytest
from pydantic import ValidationError

from app.shared.infrastructure.settings import Settings


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.delenv("APP_NAME", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("WEATHER_LATITUDE", raising=False)
    monkeypatch.delenv("WEATHER_LONGITUDE", raising=False)
    monkeypatch.delenv("WEATHER_TIMEOUT_SECONDS", raising=False)
    monkeypatch.delenv("LOG_LEVEL", raising=False)


def test_defaults_when_nothing_is_configured():
    settings = Settings(_env_file=None)

    assert settings.app_name == "Python Clean Architecture Template"
    assert settings.database_url == "sqlite:///./tasks.db"
    assert settings.weather_latitude == 51.5072
    assert settings.weather_longitude == -0.1276
    assert settings.weather_timeout_seconds == 3.0
    assert settings.log_level == "INFO"


def test_jwt_defaults():
    settings = Settings(_env_file=None)

    assert settings.jwt_algorithm == "HS256"
    assert settings.access_token_expire_minutes == 30


def test_missing_jwt_secret_fails_fast(monkeypatch):
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_short_jwt_secret_fails_fast(monkeypatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "too-short")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_invalid_log_level_fails_fast(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "VERBOSE")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_invalid_number_fails_fast(monkeypatch):
    monkeypatch.setenv("WEATHER_LATITUDE", "not-a-number")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_environment_variables_override_defaults(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./other.db")

    settings = Settings(_env_file=None)

    assert settings.database_url == "sqlite:///./other.db"


def test_reads_values_from_env_file(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("APP_NAME=My Service\nDATABASE_URL=sqlite:///./from_file.db\n")

    settings = Settings(_env_file=env_file)

    assert settings.app_name == "My Service"
    assert settings.database_url == "sqlite:///./from_file.db"


def test_environment_variable_wins_over_env_file(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("DATABASE_URL=sqlite:///./from_file.db\n")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///./from_env.db")

    settings = Settings(_env_file=env_file)

    assert settings.database_url == "sqlite:///./from_env.db"
