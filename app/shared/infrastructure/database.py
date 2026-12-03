"""Database plumbing shared by every feature. No business logic here."""

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from sqlalchemy.pool import StaticPool

from app.shared.infrastructure.settings import get_settings


class Base(DeclarativeBase):
    """Base class for ORM models (infrastructure only, never domain)."""


def create_db_engine(url: str) -> Engine:
    if not url.startswith("sqlite"):
        return create_engine(url)
    # FastAPI may run a request across threads; SQLite needs this flag.
    # An in-memory SQLite db lives in a single connection, so share it.
    pool = {"poolclass": StaticPool} if url in ("sqlite://", "sqlite:///:memory:") else {}
    return create_engine(url, connect_args={"check_same_thread": False}, **pool)


engine = create_db_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine)
