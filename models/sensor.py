from sqlalchemy import ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from models.component import BaseEntity


class Sensor(BaseEntity):
    __tablename__ = "sensor_component"

    id: Mapped[int] = mapped_column(
        ForeignKey("component.id", ondelete="CASCADE"),
        primary_key=True,
    )

    pin_trig: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    pin_echo: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    min_interval_ms: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=60,
    )

    __mapper_args__ = {
        "polymorphic_identity": "sensor",
    }

    def gpio_pins(self) -> tuple[int, ...]:
        return (
            self.pin_trig,
            self.pin_echo,
        )