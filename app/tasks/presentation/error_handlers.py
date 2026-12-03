"""Maps domain errors to HTTP responses (like a Spring @ControllerAdvice)."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.tasks.domain.task import InvalidTaskTitle, TaskNotFound


async def _invalid_task_title(_: Request, exc: InvalidTaskTitle) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": str(exc)},
    )


async def _task_not_found(_: Request, exc: TaskNotFound) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_404_NOT_FOUND,
        content={"detail": str(exc)},
    )


def register_task_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(InvalidTaskTitle, _invalid_task_title)
    app.add_exception_handler(TaskNotFound, _task_not_found)
