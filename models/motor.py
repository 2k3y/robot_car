from sqlalchemy import ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column

from models.component import BaseEntity


class Motor(BaseEntity):
    __tablename__ = "motor_component"

    id: Mapped[int] = mapped_column(
        ForeignKey("component.id", ondelete="CASCADE"),
        primary_key=True,
    )

    pin_forward: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    pin_backward: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    pin_pwm: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )

    __mapper_args__ = {
        "polymorphic_identity": "motor",
    }

    def gpio_pins(self) -> tuple[int, ...]:
        return (
            self.pin_forward,
            self.pin_backward,
            self.pin_pwm,
        )