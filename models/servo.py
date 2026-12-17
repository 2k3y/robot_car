from sqlalchemy import ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from models.component import BaseEntity


class Servo(BaseEntity):
    __tablename__ = "servo_component"

    id: Mapped[int] = mapped_column(
        ForeignKey("component.id", ondelete="CASCADE"),
        primary_key=True,
    )

    pin_servo: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    __mapper_args__ = {
        "polymorphic_identity": "servo",
    }

    def gpio_pins(self) -> tuple[int, ...]:
        return (self.pin_servo,)