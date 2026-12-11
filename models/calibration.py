from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class CalibrationPoint(Base):
    __tablename__ = "calibration"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True
    )

    # Процент PWM: 30–100
    duty_percent: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    # Измеренная скорость в м/с
    speed: Mapped[float] = mapped_column(
        Float,
        nullable=False
    )

    # Например: wood, carpet, tile
    surface: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    # Напряжение аккумулятора в вольтах
    battery_charge: Mapped[float | None] = mapped_column(
        Float,
        nullable=True
    )

    measured_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )