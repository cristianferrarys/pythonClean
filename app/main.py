from fastapi import FastAPI

from app.shared.infrastructure.settings import get_settings
from app.tasks.presentation.error_handlers import register_task_error_handlers
from app.tasks.presentation.router import router as tasks_router


def create_app() -> FastAPI:
    # The database schema is managed by Alembic: run `alembic upgrade head`.
    app = FastAPI(title=get_settings().app_name)
    app.include_router(tasks_router)
    register_task_error_handlers(app)
    return app


app = create_app()
