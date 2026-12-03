from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.shared.infrastructure.database import Base, create_db_engine
from app.shared.infrastructure.sqlalchemy_unit_of_work import SqlAlchemyUnitOfWork
from app.tasks.domain.task import Task
from app.tasks.infrastructure.sqlalchemy_task_repository import (
    SqlAlchemyTaskRepository,
)

OWNER = uuid4()


@pytest.fixture
def engine():
    engine = create_db_engine("sqlite://")
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


def _saved_task_ids(engine) -> set:
    with Session(engine) as fresh_session:
        return {task.id for task in SqlAlchemyTaskRepository(fresh_session).find_all_by_owner(OWNER)}


def test_commit_persists_changes(engine):
    task = Task.create(title="Committed", owner_id=OWNER)

    with Session(engine) as session:
        unit_of_work = SqlAlchemyUnitOfWork(session)
        with unit_of_work:
            SqlAlchemyTaskRepository(session).save(task)
            unit_of_work.commit()

    assert _saved_task_ids(engine) == {task.id}


def test_changes_are_discarded_without_commit(engine):
    with Session(engine) as session:
        with SqlAlchemyUnitOfWork(session):
            SqlAlchemyTaskRepository(session).save(Task.create(title="Forgotten", owner_id=OWNER))

    assert _saved_task_ids(engine) == set()


def test_error_rolls_back_every_change_and_propagates(engine):
    with Session(engine) as session:
        with pytest.raises(RuntimeError):
            with SqlAlchemyUnitOfWork(session):
                repository = SqlAlchemyTaskRepository(session)
                repository.save(Task.create(title="First", owner_id=OWNER))
                repository.save(Task.create(title="Second", owner_id=OWNER))
                raise RuntimeError("boom")

    assert _saved_task_ids(engine) == set()
