import logging

import pytest

from app.shared.infrastructure.logging import configure_logging


@pytest.fixture(autouse=True)
def restore_app_logger():
    logger = logging.getLogger("app")
    original_level, original_handlers = logger.level, list(logger.handlers)
    yield
    logger.setLevel(original_level)
    logger.handlers[:] = original_handlers


def test_sets_the_app_logger_level():
    configure_logging("DEBUG")

    assert logging.getLogger("app").level == logging.DEBUG


def test_app_logs_reach_the_console(capsys):
    configure_logging("INFO")

    logging.getLogger("app.tasks.example").info("hello from the app")

    assert "hello from the app" in capsys.readouterr().err


def test_is_idempotent():
    configure_logging("INFO")
    configure_logging("INFO")

    assert len(logging.getLogger("app").handlers) == 1
