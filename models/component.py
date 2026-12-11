from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class Component(Base):
    __tablename__ = "component"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    type: Mapped[str] = mapped_column(
        String(20),
        nullable=False
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    pin_forward: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    pin_backward: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    pin_pwm: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    pin_trig: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    pin_echo: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    # Дополнительное поле для подключения сервопривода
    pin_servo: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    min_interval_ms: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )