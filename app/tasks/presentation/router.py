from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.auth.presentation.dependencies import CurrentUser, get_current_user
from app.tasks.application.complete_task import CompleteTask
from app.tasks.application.create_task import CreateTask
from app.tasks.application.delete_task import DeleteTask
from app.tasks.application.list_tasks import ListTasks
from app.tasks.application.rename_task import RenameTask
from app.tasks.presentation.dependencies import (
    get_complete_task,
    get_create_task,
    get_delete_task,
    get_list_tasks,
    get_rename_task,
)
from app.tasks.presentation.schemas import CreateTaskRequest, RenameTaskRequest, TaskResponse

# Safety net: any endpoint added here later is protected even if it forgets
# to ask for the current user. FastAPI resolves get_current_user once per request.
router = APIRouter(prefix="/tasks", tags=["tasks"], dependencies=[Depends(get_current_user)])


@router.post("", status_code=status.HTTP_201_CREATED, response_model=TaskResponse)
def create_task(
    request: CreateTaskRequest,
    current_user: CurrentUser,
    use_case: Annotated[CreateTask, Depends(get_create_task)],
) -> TaskResponse:
    task = use_case.execute(title=request.title, owner_id=current_user.id)
    return TaskResponse.from_domain(task)


@router.get("", response_model=list[TaskResponse])
def list_tasks(
    current_user: CurrentUser,
    use_case: Annotated[ListTasks, Depends(get_list_tasks)],
) -> list[TaskResponse]:
    return [TaskResponse.from_domain(task) for task in use_case.execute(owner_id=current_user.id)]


@router.patch("/{task_id}/complete", response_model=TaskResponse)
def complete_task(
    task_id: UUID,
    current_user: CurrentUser,
    use_case: Annotated[CompleteTask, Depends(get_complete_task)],
) -> TaskResponse:
    task = use_case.execute(task_id=task_id, user_id=current_user.id)
    return TaskResponse.from_domain(task)


@router.delete("/{task_id}", status_code=204)
def delete_task(
    task_id: UUID,
    current_user: CurrentUser,
    use_case: Annotated[DeleteTask, Depends(get_delete_task)],
) -> None:
    use_case.execute(task_id=task_id, user_id=current_user.id)


@router.patch("/{task_id}", status_code=200)
def rename_task(
    request: RenameTaskRequest,
    task_id: UUID,
    current_user: CurrentUser,
    use_case: Annotated[RenameTask, Depends(get_rename_task)],
) -> TaskResponse:
    task = use_case.execute(new_title=request.title, task_id=task_id, user_id=current_user.id)
    return TaskResponse.from_domain(task)
