from datetime import datetime, timezone

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class BaseEntity(Base):
    """
    Общая ORM-сущность компонента.

    Общие поля хранятся в таблице component,
    параметры конкретного типа — в отдельных таблицах-наследниках.
    """

    __tablename__ = "component"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __mapper_args__ = {
        "polymorphic_on": type,
        "polymorphic_abstract": True,
    }

    def gpio_pins(self) -> tuple[int, ...]:
        """Пины, занятые конкретным компонентом."""
        raise NotImplementedError


# Совместимость с существующими запросами:
# select(Component), session.get(Component, id).
#
# Создавать Component(...) напрямую больше нельзя.
# Для этого используем Motor, Servo или Sensor.

Component = BaseEntity