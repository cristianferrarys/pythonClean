import pytest

from app.shared.infrastructure.settings import Settings


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    monkeypatch.delenv("APP_NAME", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)


def test_defaults_when_nothing_is_configured():
    settings = Settings(_env_file=None)

    assert settings.app_name == "Python Clean Architecture Template"
    assert settings.database_url == "sqlite:///./tasks.db"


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
