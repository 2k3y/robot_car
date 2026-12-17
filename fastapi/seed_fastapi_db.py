"""
Идемпотентное первоначальное заполнение
fastapi/data/db.sqlite3.

Запускать после миграции:
alembic upgrade head (из fastapi/).
"""

import sys
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parents[1])
)

import config

from sqlalchemy import select

from app.database import Base, engine, SessionLocal

from models import Car, Motor, Sensor, Servo


# Создаём недостающие таблицы в пустой БД.
# Существующую схему изменяет Alembic.
Base.metadata.create_all(bind=engine)


with SessionLocal() as session:

    # Добавляем машинку, если её ещё нет.
    if session.scalar(select(Car).limit(1)) is None:

        session.add(
            Car(
                name="robot_car",
                wheel_radius=33.75,
            )
        )

    # Создаём компоненты, если их ещё нет.
    if (
        session.scalar(select(Motor).limit(1)) is None
        and session.scalar(select(Servo).limit(1)) is None
        and session.scalar(select(Sensor).limit(1)) is None
    ):

        # Моторы.
        for motor_id, pins in config.MOTORS.items():

            session.add(
                Motor(
                    id=motor_id,
                    name=pins["name"],
                    pin_forward=pins["forward"],
                    pin_backward=pins["backward"],
                    pin_pwm=pins["pwm"],
                )
            )

        # Серво.
        session.add(
            Servo(
                id=5,
                name="ultrasonic_servo",
                pin_servo=config.SERVO["pin"],
            )
        )

        # Ультразвуковой датчик.
        session.add(
            Sensor(
                id=6,
                name="ultrasonic_sensor",
                pin_trig=config.ULTRASONIC["trigger"],
                pin_echo=config.ULTRASONIC["echo"],
                min_interval_ms=60,
            )
        )

    session.commit()


print(
    "БД инициализирована:",
    Path(__file__).resolve().parent / "data" / "db.sqlite3",
)