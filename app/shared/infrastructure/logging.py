"""Console logging for the application's own loggers.

Uvicorn configures only its own loggers; without this, logs from `app.*`
and `httpx` have no handler and are silently dropped below WARNING.
"""

import logging

_HANDLER_NAME = "app-console"
_LOGGERS = ("app", "httpx")
_FORMAT = "%(asctime)s %(levelname)-8s %(name)s: %(message)s"


def configure_logging(level: str) -> None:
    formatter = logging.Formatter(_FORMAT)
    for name in _LOGGERS:
        logger = logging.getLogger(name)
        logger.setLevel(level)
        # Idempotent: replace our handler instead of stacking duplicates.
        logger.handlers[:] = [h for h in logger.handlers if h.get_name() != _HANDLER_NAME]
        handler = logging.StreamHandler()
        handler.set_name(_HANDLER_NAME)
        handler.setFormatter(formatter)
        logger.addHandler(handler)
