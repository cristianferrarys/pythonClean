from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel

from app.tasks.domain.task import Task


class CreateTaskRequest(BaseModel):
    title: str


class TaskResponse(BaseModel):
    id: UUID
    title: str
    completed: bool

    @classmethod
    def from_domain(cls, task: Task) -> TaskResponse:
        return cls(id=task.id, title=task.title, completed=task.completed)
