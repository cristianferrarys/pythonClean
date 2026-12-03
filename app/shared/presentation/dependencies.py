"""Request-scoped dependencies shared by every feature's composition root."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.shared.application.unit_of_work import UnitOfWork
from app.shared.infrastructure.database import SessionLocal
from app.shared.infrastructure.sqlalchemy_unit_of_work import SqlAlchemyUnitOfWork


def get_session() -> Iterator[Session]:
    # One session per request (request scope); closed when the request ends.
    with SessionLocal() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]


def get_unit_of_work(session: SessionDep) -> UnitOfWork:
    # FastAPI caches get_session per request, so repositories and the unit of
    # work receive the same session and share one transaction.
    return SqlAlchemyUnitOfWork(session)


UnitOfWorkDep = Annotated[UnitOfWork, Depends(get_unit_of_work)]
