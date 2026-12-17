import config

from sqlalchemy import select

from db.database import SessionLocal

from models import Car, Motor, Sensor, Servo

from repositories.component_repository import ComponentRepository
from services.component_service import ComponentService


def seed_database():

    with SessionLocal() as session:

        # Создаём машинку, если её ещё нет.
        car = session.scalar(
            select(Car).where(Car.name == "robot_car")
        )

        if car is None:
            session.add(
                Car(
                    name="robot_car",
                    wheel_radius=33.75,
                )
            )

            session.commit()

            print("Машинка добавлена в БД.")

        # Создаём сервис компонентов.
        repository = ComponentRepository(session)
        service = ComponentService(repository)

        # Если компоненты уже существуют,
        # повторно весь комплект не добавляем.
        if service.list():
            print("Компоненты уже существуют. Заполнение пропущено.")
            return

        # Добавляем четыре мотора.
        for motor_id, pins in config.MOTORS.items():

            service.add(
                Motor(
                    id=motor_id,
                    name=pins["name"],
                    pin_forward=pins["forward"],
                    pin_backward=pins["backward"],
                    pin_pwm=pins["pwm"],
                )
            )

        # Добавляем сервопривод.
        service.add(
            Servo(
                id=5,
                name="ultrasonic_servo",
                pin_servo=config.SERVO["pin"],
            )
        )

        # Добавляем ультразвуковой датчик.
        service.add(
            Sensor(
                id=6,
                name="ultrasonic_sensor",
                pin_trig=config.ULTRASONIC["trigger"],
                pin_echo=config.ULTRASONIC["echo"],
                min_interval_ms=60,
            )
        )

        print("Все компоненты успешно добавлены")


if __name__ == "__main__":
    seed_database()