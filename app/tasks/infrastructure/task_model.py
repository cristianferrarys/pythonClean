from uuid import UUID

from sqlalchemy import Boolean, Float, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.shared.infrastructure.database import Base


class TaskModel(Base):
    """ORM model: how a task is stored. Not the domain Task."""

    __tablename__ = "tasks"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    # Indexed: every listing filters by owner. No ForeignKey to users on
    # purpose: it would couple the tasks feature's schema to the auth feature.
    owner_id: Mapped[UUID] = mapped_column(Uuid, index=True)
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    # Weather value object flattened into columns; both NULL when unavailable.
    weather_temperature_celsius: Mapped[float | None] = mapped_column(Float)
    weather_description: Mapped[str | None] = mapped_column(String(100))
