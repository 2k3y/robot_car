from datetime import datetime, timezone

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String
)
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class Movement(Base):
    __tablename__ = "movement"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    # Ссылка на машинку из таблицы car
    car_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("car.id"),
        nullable=False
    )

    direction: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    # Скорость в метрах в секунду
    speed: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    # Целевое расстояние в метрах
    target_distance: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    # Целевое время в секундах
    target_duration: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    # Фактическое время в секундах
    actual_duration: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    # RUNNING, DONE, STOPPED, FAILED
    status: Mapped[str] = mapped_column(
        String(20),
        default="RUNNING",
        nullable=False
    )

    # COMPLETED, USER, OBSTACLE, ERROR
    stop_reason: Mapped[str | None] = mapped_column(
        String(20),
        nullable=True
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )