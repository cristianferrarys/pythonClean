from fastapi import FastAPI

from app.auth.presentation.error_handlers import register_auth_error_handlers
from app.auth.presentation.router import router as auth_router
from app.shared.infrastructure.logging import configure_logging
from app.shared.infrastructure.settings import get_settings
from app.tasks.presentation.error_handlers import register_task_error_handlers
from app.tasks.presentation.router import router as tasks_router


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    # The database schema is managed by Alembic: run `alembic upgrade head`.
    app = FastAPI(title=settings.app_name)
    app.include_router(auth_router)
    app.include_router(tasks_router)
    register_auth_error_handlers(app)
    register_task_error_handlers(app)
    return app


app = create_app()
